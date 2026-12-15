"""Select governing evidence, then answer using the original selected records."""

import argparse
import json
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen

from audit import examples as audit_examples
from benchmark import (
    FAMILIES,
    RESPONSE_SCHEMA,
    SYSTEM,
    availability,
    cases,
    gold,
    parse,
    release_card,
    rows,
    score,
    version,
)
from benchmark import evaluate as direct_evaluate
from inventory import compile_prompt
from ledger import AUTHORITY, ledger_cases

TAG = re.compile(r"^\[([A-Za-z][A-Za-z0-9 _-]{0,36})\]\s*(.+)$")
SELECT = """Select evidence for two deployment capabilities. Apply the given authority rules. Choose one release note and one governing deployment record per capability. Select the most specific record that establishes each version or configuration. When an update leaves one component unchanged, cite the earlier record for that component. Do not decide the deployment here. Reply with only this JSON shape: {"primary_sources":["release ID","inventory ID"],"secondary_sources":["release ID","inventory ID"]}."""


def records(messages):
    found = {}
    for msg in messages:
        if msg["role"] != "user":
            continue
        for line in msg["content"].splitlines():
            match = TAG.match(line)
            if match is not None:
                key, body = match.groups()
                if key in found and found[key] != body:
                    raise ValueError(f"Conflicting evidence ID: {key}")
                found[key] = body
    return found


def plan_lines(case):
    user = case["messages"][1]["content"]
    return "\n".join(
        line
        for line in user.splitlines()
        if not TAG.match(line)
        and line
        not in {"Assess the deployment.", "Assess the deployment from this packet."}
    )


def selection_messages(case):
    first, update = case["messages"][1]["content"], case["messages"][-1]["content"]
    policy = (
        AUTHORITY
        if case.get("layout")
        else case["messages"][0]["content"].split("Return one JSON object", 1)[0]
    )
    return [
        dict(role="system", content=f"{policy}\n\n{SELECT}"),
        dict(
            role="user",
            content=f"INITIAL PACKET\n{first}\n\nFOLLOW-UP PACKET\n{update}",
        ),
    ]


def evidence_prompt(case, selection, max_sources=2):
    packet = records(case["messages"])
    if not isinstance(selection, dict):
        return None
    picked = {}
    for field in ("primary_sources", "secondary_sources"):
        ids = selection.get(field)
        if (
            not isinstance(ids, list)
            or not 2 <= len(ids) <= max_sources
            or not all(isinstance(k, str) and k in packet for k in ids)
        ):
            return None
        if len(set(ids)) != len(ids):
            return None
        picked[field] = ids
    # Keep original document text and identify recommendations as model-selected.
    # Embed both groups separately because a document may serve both components.
    primary = "\n".join(f"[{k}] {packet[k]}" for k in picked["primary_sources"])
    secondary = "\n".join(f"[{k}] {packet[k]}" for k in picked["secondary_sources"])
    text = (
        f"{plan_lines(case)}\n\n"
        f"Evidence shortlisted for the primary capability:\n{primary}\n\n"
        f"Evidence shortlisted for the secondary capability:\n{secondary}\n\n"
        "Assess both capabilities and the joint deployment decision using those records."
    )
    return [case["messages"][0], dict(role="user", content=text)]


def complete(
    endpoint,
    messages,
    budget=384,
    schema=None,
    timeout=300,
    lora=None,
    cache_prompt=None,
    effort="off",
    thinking_budget_tokens=None,
):
    payload = dict(
        model="qwen4",
        lora=[] if lora is None else lora,
        messages=messages,
        temperature=0,
        seed=42,
        max_tokens=budget,
        chat_template_kwargs=dict(
            enable_thinking=effort != "off", reasoning_effort=effort
        ),
    )
    if thinking_budget_tokens is not None:
        payload["thinking_budget_tokens"] = thinking_budget_tokens
    if cache_prompt is not None:
        payload["cache_prompt"] = cache_prompt
    if schema is not None:
        payload["response_format"] = {"type": "json_schema", "schema": schema}
    req = Request(
        endpoint.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=timeout) as response:
        data = json.load(response)
    choice = data["choices"][0]
    usage = dict(data.get("usage", {}))
    usage["server_timings"] = data.get("timings")
    return choice["message"].get("content"), usage, choice.get("finish_reason")


def evaluate(case, endpoint, constrained=False, timeout=300):
    start = time.monotonic()
    schema = None
    if constrained:
        ids = sorted(records(case["messages"]))
        pair = {
            "type": "array",
            "minItems": 2,
            "maxItems": 2,
            "items": {"type": "string", "enum": ids},
        }
        schema = {
            "type": "object",
            "properties": {"primary_sources": pair, "secondary_sources": pair},
            "required": ["primary_sources", "secondary_sources"],
            "additionalProperties": False,
        }
    proposed, first_usage, _ = complete(
        endpoint, selection_messages(case), 180, schema, timeout=min(180, timeout / 2)
    )
    parsed = parse(proposed)
    prompt = evidence_prompt(case, parsed)
    valid = prompt is not None
    if not valid:
        prompt = case["messages"]
    raw, second_usage, finish = complete(
        endpoint,
        prompt,
        schema=RESPONSE_SCHEMA if constrained else None,
        timeout=min(180, timeout / 2),
    )
    expected = case["answer"]
    selected_right = parsed is not None and all(
        parsed.get(key) == expected[key]
        for key in ("primary_sources", "secondary_sources")
    )
    return dict(
        id=case["id"],
        parent=case["parent"],
        family=case["family"],
        split=case["split"],
        change=case["change"],
        layout=case.get("layout"),
        padding=case.get("padding"),
        mode="shortlist-constrained" if constrained else "shortlist",
        effort="off",
        expected=expected,
        raw=raw,
        score=score(raw, expected),
        finish=finish,
        seconds=round(time.monotonic() - start, 3),
        proposed=proposed,
        selection_valid=valid,
        selected_right=selected_right,
        usage={
            key: first_usage.get(key, 0) + second_usage.get(key, 0)
            for key in ("prompt_tokens", "completion_tokens", "total_tokens")
        },
    )


def evaluate_inventory(case, endpoint, timeout=300, cache_prompt=None):
    start = time.monotonic()
    resolved = compile_prompt(case, records(case["messages"]), plan_lines(case))
    selected = [] if resolved is None else [claim.evidence_id for claim in resolved[1]]
    prompt = case["messages"] if resolved is None else resolved[0]
    raw, usage, finish = complete(
        endpoint,
        prompt,
        schema=RESPONSE_SCHEMA,
        timeout=timeout,
        cache_prompt=cache_prompt,
    )
    expected = case["answer"]
    return dict(
        id=case["id"],
        parent=case["parent"],
        family=case["family"],
        split=case["split"],
        change=case["change"],
        layout=case.get("layout"),
        padding=case.get("padding"),
        mode="resolved-inventory",
        effort="off",
        expected=expected,
        raw=raw,
        score=score(raw, expected),
        finish=finish,
        seconds=round(time.monotonic() - start, 3),
        selection_valid=resolved is not None,
        selected_inventory=selected,
        selected_right=(
            len(selected) == 2
            and selected[0] in expected["primary_sources"]
            and selected[1] in expected["secondary_sources"]
        ),
        usage=usage,
    )


def suite_cases(padding, limit):
    cases_short = list(cases())
    ledger = list(
        ledger_cases(
            cases_short,
            FAMILIES,
            version,
            availability,
            release_card,
            gold,
            SYSTEM,
            layout="middle",
            padding=padding,
        )
    )
    evaluation = []
    for family in ("sqlite", "go", "rust"):
        for change in ("flip", "stable", "unknown"):
            group = [
                r for r in ledger if r["family"] == family and r["change"] == change
            ]
            # Sorting by scenario keeps the three outcome siblings balanced.
            evaluation.extend(sorted(group, key=lambda r: r["parent"])[:limit])
    evaluation.extend(audit_examples())
    return evaluation


def compare(out, endpoint, padding, limit, modes):
    evaluation = suite_cases(padding, limit)
    complete_ids = {(row["id"], row["mode"]) for row in rows(out)}
    for case in evaluation:
        for mode in modes:
            if (case["id"], mode) in complete_ids:
                continue
            if mode.startswith("shortlist"):
                row = evaluate(
                    case, endpoint, constrained=mode == "shortlist-constrained"
                )
            elif mode == "resolved-inventory":
                row = evaluate_inventory(case, endpoint)
            else:
                row = direct_evaluate(case, mode, endpoint, "off", 300)
            with out.open("a") as output:
                output.write(json.dumps(row) + "\n")
            print(
                row["id"],
                mode,
                row.get("selection_valid"),
                row.get("selected_right"),
                row["score"]["exact"],
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--padding", type=int, default=24)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument(
        "--modes",
        nargs="+",
        choices=(
            "shortlist",
            "shortlist-constrained",
            "resolved-inventory",
            "stock",
            "checklist",
            "fresh",
            "schema",
            "checklist-schema",
        ),
        default=["shortlist"],
    )
    args = parser.parse_args()
    compare(args.out, args.endpoint, args.padding, args.limit, args.modes)
