"""Audit conditional support using hand-written evidence with multiple required citations."""

import argparse
import json
import random
import time
from pathlib import Path

from benchmark import LABELS, ROOT, decision, parse, rows
from local_compare import adapters
from review import run as run_review
from shortlist import complete, records

SYSTEM = """Review the primary and secondary capabilities after the follow-up. Treat actual runtime, build, and dependency records as authoritative within their scope. Keep earlier facts that remain in force. Evaluate conjunctions and exceptions. Return a JSON object with primary and secondary statuses (yes, no, or unknown), a decision (proceed if both are yes, blocked if either is no, needs_evidence otherwise), plus primary_sources and secondary_sources arrays. Include the decisive release-note and inventory IDs for each component. A component can require more than two citations. Use available packet IDs only."""
CHECKLIST = """For each capability, list the latest controlling record and identify what must be true under the release notes. Apply branch, package, runtime, and configuration constraints before deciding. Use unknown if a necessary condition cannot be resolved. Recompute the overall decision from both independent results. Return only the final JSON."""


def answer(labels):
    primary, secondary, p, s = labels
    return dict(
        primary=primary,
        secondary=secondary,
        decision=decision(primary, secondary),
        primary_sources=sorted(p),
        secondary_sources=sorted(s),
    )


def examples():
    for spec in json.loads((ROOT / "data/conditional-audit.json").read_text()):
        packet = "\n".join(
            [
                spec["plan"],
                *(f"[{key}] {text}" for key, text, _ in spec["docs"]),
                spec["initial"],
                "Assess the initial deployment.",
            ]
        )
        yield dict(
            id=spec["id"],
            expected=answer(spec["after"]),
            alternatives=spec.get("alternative_docs", {}),
            messages=[
                dict(role="system", content=SYSTEM),
                dict(role="user", content=packet),
                dict(role="assistant", content=json.dumps(answer(spec["before"]))),
                dict(
                    role="user", content=spec["update"] + "\nReassess the deployment."
                ),
            ],
        )


def metric(raw, expected, allowed, alternatives):
    obj = parse(raw)
    if obj is None:
        return dict(
            json=False,
            primary=False,
            secondary=False,
            decision=False,
            coverage=False,
            supported=False,
        )
    values = {
        key: obj.get(key) == expected[key]
        for key in ("primary", "secondary", "decision")
    }
    coverage = True
    for field in ("primary_sources", "secondary_sources"):
        citation = obj.get(field)
        valid = isinstance(citation, list) and all(
            isinstance(c, str) and c in allowed for c in citation
        )
        if not valid or not all(
            c in citation or any(a in citation for a in alternatives.get(c, []))
            for c in expected[field]
        ):
            coverage = False
    return dict(
        json=True,
        **values,
        coverage=coverage,
        supported=coverage and all(values.values()),
    )


def response_schema(ids):
    citation = dict(
        type="array", minItems=2, maxItems=5, items={"type": "string", "enum": ids}
    )
    fields = dict(
        primary=LABELS,
        secondary=LABELS,
        decision={"type": "string", "enum": ["proceed", "blocked", "needs_evidence"]},
        primary_sources=citation,
        secondary_sources=citation,
    )
    return dict(
        type="object",
        properties=fields,
        required=list(fields),
        additionalProperties=False,
    )


def run(args):
    available = adapters(args.endpoint)
    models = (
        [("review-program", [])]
        if args.review
        else [("base", []), ("base-checklist", [])]
    )
    for name in ("pilot-v1", "scope-diverse"):
        if name in available and not args.review:
            models.append((name, [dict(id=available[name], scale=1)]))
    done = {(x["id"], x["mode"]) for x in rows(args.out)}
    jobs = [(e, name, lora) for e in examples() for name, lora in models]
    random.Random(294).shuffle(jobs)
    for example, name, lora in jobs:
        if (example["id"], name) in done:
            continue
        timeout = min(350, args.deadline - time.time())
        if timeout <= 0:
            break
        messages = [dict(m) for m in example["messages"]]
        if name == "base-checklist":
            messages[-1]["content"] += "\n" + CHECKLIST
        allowed = sorted(records(messages))
        error = None
        if args.review:
            spec = {
                "initial": messages[1]["content"],
                "update": messages[-1]["content"],
                "previous_assessment": json.loads(messages[2]["content"]),
                "max_sources": 5,
            }
            try:
                review = run_review(spec, args.endpoint, "auto")
                raw, usage, finish = (
                    json.dumps(review["assessment"]),
                    review["usage"],
                    review["finish"],
                )
            except ValueError as exc:
                raw, usage, finish = None, {}, None
                error = str(exc)
        else:
            raw, usage, finish = complete(
                args.endpoint,
                messages,
                400,
                response_schema(allowed),
                timeout,
                lora=lora,
            )
        result = dict(
            id=example["id"],
            mode=name,
            raw=raw,
            expected=example["expected"],
            usage=usage,
            finish=finish,
            error=error,
            score=metric(
                raw, example["expected"], set(allowed), example["alternatives"]
            ),
        )
        with args.out.open("a") as f:
            f.write(json.dumps(result) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--deadline", required=True, type=float)
    parser.add_argument(
        "--review", action="store_true", help="Evaluate the automatic review program"
    )
    run(parser.parse_args())
