"""Separate revision-scope extraction, evidence reading, and decision composition."""

import argparse
import json
import random
import time
from pathlib import Path
from urllib.error import HTTPError, URLError

from audit import examples as audit_examples
from benchmark import LABELS, decision, parse, rows, score
from multi_update import sample_balanced
from shortlist import complete, evidence_prompt, records

EXTRACT = """Identify which deployment records govern two capabilities. The first packet contains the initial requirements, release notes, and inventory. For each capability select its release note, the initial inventory that established its state, and a follow-up record only if it changes or explicitly confirms the state of that capability. A record can control both sides. A statement that the other side is unchanged does not establish its version. Ignore advisory proposals and staging. Use an empty update_id when the old inventory still controls. Do not decide whether a capability is available. Return a JSON object with primary and secondary, each containing release_id, initial_id and update_id. Use only IDs that appear in the corresponding packets."""


def shape(initial, update):
    old_ids = sorted(initial)
    new_ids = ["", *sorted(update)]
    fields = dict(
        release_id={"type": "string", "enum": old_ids},
        initial_id={"type": "string", "enum": old_ids},
        update_id={"type": "string", "enum": new_ids},
    )
    plan = {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"primary": plan, "secondary": plan},
        "required": ["primary", "secondary"],
        "additionalProperties": False,
    }


def resolve(answer, initial, update):
    if not isinstance(answer, dict):
        raise ValueError("The model did not extract revision scope")
    chosen = {}
    for component in ("primary", "secondary"):
        item = answer.get(component)
        if not isinstance(item, dict) or set(item) != {
            "release_id",
            "initial_id",
            "update_id",
        }:
            raise ValueError(f"Invalid scope for {component}")
        doc, old, new = (item[k] for k in ("release_id", "initial_id", "update_id"))
        if not all(isinstance(key, str) for key in (doc, old, new)):
            raise ValueError(f"Invalid evidence IDs for {component}")
        if (
            doc not in initial
            or old not in initial
            or doc == old
            or (new and new not in update)
        ):
            raise ValueError(f"Evidence ID is outside its packet for {component}")
        chosen[f"{component}_sources"] = sorted((doc, new or old))
    return chosen


def evaluate(case, endpoint, timeout):
    prior = case["messages"][1]
    update = case["messages"][-1]
    initial_records, update_records = records([prior]), records([update])
    read_schema = shape(initial_records, update_records)
    messages = [
        dict(role="system", content=EXTRACT),
        dict(
            role="user",
            content="INITIAL PACKET\n"
            + prior["content"]
            + "\n\nFOLLOW-UP PACKET\n"
            + update["content"],
        ),
    ]
    extraction, read_usage, _ = complete(
        endpoint, messages, 200, read_schema, timeout=timeout / 2
    )
    status_schema = {
        "type": "object",
        "properties": {"primary": LABELS, "secondary": LABELS},
        "required": ["primary", "secondary"],
        "additionalProperties": False,
    }
    choice = None
    try:
        choice = resolve(parse(extraction), initial_records, update_records)
        selected = evidence_prompt(case, choice)
        if selected is None:
            raise ValueError("Selected evidence could not be read")
        selected[0] = dict(
            role="system",
            content=(
                "Read the supplied release and inventory records. Infer each capability status as "
                "yes, no, or unknown. Assess only from those records. Return JSON with primary and secondary."
            ),
        )
        predicted, judge_usage, finish = complete(
            endpoint, selected, 120, status_schema, timeout=timeout / 2
        )
        states = parse(predicted)
        if states is None or any(
            states.get(k) not in ("yes", "no", "unknown")
            for k in ("primary", "secondary")
        ):
            raise ValueError("The status judgment was invalid")
        result = dict(
            **states,
            decision=decision(states["primary"], states["secondary"]),
            **choice,
        )
        raw = json.dumps(result, separators=(",", ":"))
        error = None
    except ValueError as exc:
        error = str(exc)
        judge_usage = {}
        finish = None
        raw = None
    expected = case["answer"]
    usage = {
        key: read_usage.get(key, 0) + judge_usage.get(key, 0)
        for key in ("prompt_tokens", "completion_tokens", "total_tokens")
    }
    return dict(
        id=case["id"],
        parent=case["parent"],
        family=case["family"],
        split=case["split"],
        mode="scope-first",
        effort="off",
        scope=case.get("scope"),
        change=case["change"],
        extraction=extraction,
        selected=choice,
        error=error,
        raw=raw,
        usage=usage,
        finish=finish,
        expected=expected,
        score=score(raw, expected),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--deadline", type=float, required=True)
    args = parser.parse_args()
    done = {r["id"] for r in rows(args.out)}
    dataset = list(audit_examples()) + sample_balanced(("go", "rust"), 2, 829)
    random.Random(555).shuffle(dataset)
    for case in dataset:
        if case["id"] in done:
            continue
        remaining = min(360, args.deadline - time.time())
        if remaining <= 0:
            break
        try:
            row = evaluate(case, args.endpoint, remaining)
        except (HTTPError, URLError, TimeoutError) as exc:
            with args.out.with_suffix(".errors.jsonl").open("a") as f:
                f.write(json.dumps(dict(id=case["id"], error=str(exc))) + "\n")
            continue
        with args.out.open("a") as f:
            f.write(json.dumps(row) + "\n")
