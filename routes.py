"""Evaluate migration route selection and a programmatic decision baseline."""

import argparse
import json
import random
import time
from pathlib import Path

from benchmark import ROOT, parse, rows
from shortlist import complete

STATES = ("yes", "no", "unknown")


def solve(route_table, capabilities):
    if not capabilities or not all(
        status in STATES for status in capabilities.values()
    ):
        raise ValueError("Every capability needs a supported status")
    status_by_route = {}
    eligible = []
    for route in route_table:
        statuses = [capabilities[r] for r in route["requires"]]
        status = (
            "blocked"
            if "no" in statuses
            else "uncertain"
            if "unknown" in statuses
            else "feasible"
        )
        status_by_route[route["name"]] = status
        if status == "feasible":
            eligible.append((route["cost"], route["name"]))
    if eligible:
        return min(eligible)[1], status_by_route
    return (
        "verify" if "uncertain" in status_by_route.values() else "blocked"
    ), status_by_route


def examples():
    specs = json.loads((ROOT / "data/routes.json").read_text())
    for spec in specs:
        requirements = spec["requirements"]
        routes = spec["routes"]
        lines = [f"{key}: {description}" for key, description in requirements.items()]
        notes = [note[0] for note in spec["sources"]]
        options = [
            f"{r['name']} has cost {r['cost']} and requires {' and '.join(r['requires'])}."
            for r in routes
        ]
        initial_state = dict(zip(requirements, spec["initial_states"], strict=True))
        prior_choice, _ = solve(routes, initial_state)
        context = "\n".join(
            [
                spec["title"],
                "Requirements:",
                *lines,
                "Release evidence:",
                *notes,
                "Routes:",
                *options,
                "Initial inventory: " + spec["initial"],
            ]
        )
        prior = json.dumps(
            dict(capabilities=initial_state, recommendation=prior_choice)
        )
        for change, update, labels in spec["updates"]:
            current = dict(zip(requirements, labels, strict=True))
            choice, route_status = solve(routes, current)
            yield dict(
                id=f"{spec['id']}-{change}",
                group=spec["id"],
                current=current,
                routes=routes,
                expected=choice,
                route_status=route_status,
                messages=[
                    dict(role="user", content=context),
                    dict(role="assistant", content=prior),
                    dict(role="user", content=f"Confirmed update: {update} Reassess."),
                ],
                citations=[note[1] for note in spec["sources"]],
            )


def contract(case, mode):
    requirements = list(case.get("capability_ids") or case["current"])
    properties = {
        "capabilities": {
            "type": "object",
            "properties": {
                k: {"type": "string", "enum": list(STATES)} for k in requirements
            },
            "required": requirements,
            "additionalProperties": False,
        }
    }
    if mode == "direct":
        properties["recommendation"] = {
            "type": "string",
            "enum": [r["name"] for r in case["routes"]] + ["blocked", "verify"],
        }
    schema = dict(
        type="object",
        properties=properties,
        required=list(properties),
        additionalProperties=False,
    )
    system = (
        "Determine the status of each capability after the confirmed update. Use the given release evidence. "
        "Unchanged facts carry forward. Answer in JSON with capability statuses yes, no, or unknown."
    )
    if mode == "direct":
        system += (
            " Also give the cheapest route whose every capability is yes. If no route qualifies, "
            "use verify if at least one route has unknowns and no no, and blocked otherwise. "
            "A cheaper unknown route never displaces a proven feasible route. Break cost ties by name."
        )
    return [dict(role="system", content=system), *case["messages"]], schema


def test_model(case, mode, endpoint, timeout):
    messages, schema = contract(case, mode)
    raw, usage, finish = complete(endpoint, messages, schema=schema, timeout=timeout)
    answer = parse(raw)
    capabilities = answer.get("capabilities", {}) if answer else {}
    legal = (
        isinstance(capabilities, dict)
        and set(capabilities) == set(case["current"])
        and all(v in STATES for v in capabilities.values())
    )
    if mode == "program" and legal:
        recommendation, _ = solve(case["routes"], capabilities)
    elif mode == "direct" and answer:
        recommendation = answer.get("recommendation")
    else:
        recommendation = None
    return dict(
        id=case["id"],
        group=case["group"],
        mode=mode,
        raw=raw,
        capabilities=capabilities,
        recommendation=recommendation,
        expected=case["expected"],
        expected_capabilities=case["current"],
        score=bool(recommendation == case["expected"]),
        all_capabilities=bool(legal and capabilities == case["current"]),
        finish=finish,
        usage=usage,
    )


def validate_plan(spec):
    matrix = spec.get("requirements")
    routes = spec.get("routes")
    if (
        not isinstance(matrix, dict)
        or not matrix
        or not all(
            isinstance(k, str) and k and isinstance(v, str) and v.strip()
            for k, v in matrix.items()
        )
    ):
        raise ValueError(
            "requirements must map capability IDs to nonempty descriptions"
        )
    if not isinstance(routes, list) or not routes:
        raise ValueError("Provide at least one candidate route")
    names = set()
    for option in routes:
        if not isinstance(option, dict):
            raise ValueError("Each route must be a JSON object")
        name, cost, requires = (
            option.get("name"),
            option.get("cost"),
            option.get("requires"),
        )
        if (
            not isinstance(name, str)
            or not name.strip()
            or name in {"verify", "blocked"}
            or name in names
        ):
            raise ValueError("Routes need distinct names other than verify and blocked")
        if type(cost) is not int or cost < 0:
            raise ValueError(f"{name} needs a nonnegative integer cost")
        if (
            not isinstance(requires, list)
            or not requires
            or not all(isinstance(k, str) and k in matrix for k in requires)
        ):
            raise ValueError(f"{name} must require existing capabilities")
        names.add(name)
    for field in ("release_evidence", "initial", "update"):
        if not isinstance(spec.get(field), str) or not spec[field].strip():
            raise ValueError(f"{field} must be nonempty text")
    return matrix, routes


def choose_route(spec, endpoint):
    requirements, routes = validate_plan(spec)
    descriptions = "\n".join(f"{key}: {value}" for key, value in requirements.items())
    user_message = (
        f"Capabilities:\n{descriptions}\n\n"
        f"Release evidence:\n{spec['release_evidence']}\n\n"
        f"Initial inventory:\n{spec['initial']}\n\n"
        f"Confirmed update:\n{spec['update']}"
    )
    packet = dict(
        capability_ids=list(requirements),
        routes=routes,
        messages=[dict(role="user", content=user_message)],
    )
    messages, schema = contract(packet, "program")
    raw, usage, finish = complete(endpoint, messages, schema=schema)
    answer = parse(raw)
    statuses = answer.get("capabilities") if answer else None
    if not isinstance(statuses, dict) or set(statuses) != set(requirements):
        raise ValueError("The model did not classify every capability")
    route, route_statuses = solve(routes, statuses)
    return dict(
        recommendation=route,
        capabilities=statuses,
        routes=route_statuses,
        usage=usage,
        finish=finish,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path, nargs="?")
    parser.add_argument(
        "--packet", type=Path, help="Review a new migration plan with evidence"
    )
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--deadline", type=float, default=None)
    args = parser.parse_args()
    if args.packet:
        try:
            print(
                json.dumps(
                    choose_route(json.loads(args.packet.read_text()), args.endpoint),
                    indent=2,
                )
            )
        except ValueError as exc:
            parser.exit(1, f"Route needs human verification. {exc}\n")
        raise SystemExit(0)
    if args.out is None:
        parser.error("Provide an audit output path or --packet")
    done = {(row["id"], row["mode"]) for row in rows(args.out)}
    jobs = [(case, mode) for case in examples() for mode in ("direct", "program")]
    random.Random(5791).shuffle(jobs)
    for case, mode in jobs:
        if (case["id"], mode) in done:
            continue
        remaining = (
            300
            if args.deadline is None
            else max(0, min(300, args.deadline - time.time()))
        )
        if not remaining:
            break
        result = test_model(case, mode, args.endpoint, remaining)
        with args.out.open("a") as f:
            f.write(json.dumps(result) + "\n")
