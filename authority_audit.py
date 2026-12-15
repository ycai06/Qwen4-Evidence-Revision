"""Run paired evidence-authority comparisons on sourced deployment histories."""

import argparse
import hashlib
import json
import random
import re
import time
from collections import Counter
from functools import partial
from pathlib import Path
from urllib.error import URLError

from authority import assess
from authority_extract import extract_assessment
from authority_stress import STRESS_LAYOUTS, decorate
from benchmark import ROOT, decision, rows, score
from conditional_audit import response_schema
from local_compare import adapters
from review import run as review
from shortlist import complete

FIXTURES = ROOT / "data/authority-audit.json"
METHODS = ("base", "checklist", "adapter", "extract", "typed", "lexical", "gated")
EXPLORATORY_METHODS = (
    "checklist-encoded",
    "checklist-low",
    "checklist-high",
    "checklist-capped",
    "gated-unique",
    "gated-described",
    "gated-anchored",
)
LAYOUTS = ("forward", "reverse", "rotated", "fresh")
EXPLORATORY_LAYOUTS = ("neutral", "incident", "hindsight", *STRESS_LAYOUTS)
CHECKLIST = (
    "Make a field-by-field authority table before answering. Filter records by target scope "
    "and cutoff. Apply withdrawals only to their specified fields. Rank the remaining "
    "observations for each field by issuer rank and then by version of the observation "
    "(its revision number). Keep all tied possibilities. Retain unaffected observations. "
    "Evaluate each requirement across tied possible values. A disagreement only changes the "
    "answer to unknown if it can change the outcome. Recompute both capabilities and cite "
    "each rule and each accepted field observation and active withdrawal used."
)
SYSTEM = """You are auditing a local deployment packet. Report whether each capability is
supported under the stated rules and the packet's evidence authority policy.
Return primary and secondary values of yes, no, or unknown, plus a decision
of proceed if both are yes, blocked if either is no, needs_evidence otherwise.
Cite each release rule and every controlling record used, including competing
top-ranked records and applicable withdrawal notices. Cite a rule alone if the
record is absent without a withdrawal. Cite each ID at most once per capability.
Use the exact evidence IDs in primary_sources and secondary_sources. No prose."""
DEFAULT_RANKS = dict(probe=3, east=3, west=3, inventory=1, registry=1)


def expected(labels, ids):
    primary, secondary, p, s = labels
    return dict(
        primary=primary,
        secondary=secondary,
        decision=decision(primary, secondary),
        primary_sources=sorted([ids["rule-p"], *(ids[key] for key in p)]),
        secondary_sources=sorted([ids["rule-s"], *(ids[key] for key in s)]),
    )


def render_record(record, fields):
    withdrawal = record.get("withdraws", {})
    withdrawal_text = (
        "; ".join(
            f"{field} from {', '.join(targets)}"
            for field, targets in sorted(withdrawal.items())
        )
        or "none"
    )
    revision = f"revision {record['revision']}"
    if "observed_revision" in record:
        revision = (
            f"effective {revision}, recorded at revision {record['observed_revision']}"
        )
    return (
        f"[{record['id']}] Issuer {record['issuer']}, scope {record['scope']}, "
        f"{revision}. Reported fields: {', '.join(fields) or 'none'}. "
        f"Withdrawals: {withdrawal_text}. {record['text']}"
    )


def sentence_for(field, ranks):
    ordered = sorted(ranks.items(), key=lambda item: (-item[1], item[0]))
    return f"{field}: " + ", ".join(f"{issuer}={rank}" for issuer, rank in ordered)


def prepare_history(spec, layout):
    if layout in STRESS_LAYOUTS:
        return decorate(prepare_history(spec, "forward"), layout, render_record)
    replay = spec.get("replay")
    if bool(replay) != (layout in {"incident", "hindsight"}):
        raise ValueError("Dual-cutoff fixtures require incident or hindsight layouts")
    known_by = replay[layout]["known_by"] if replay else None
    original = spec["initial"] + spec["update"]
    original_ids = ["rule-p", "rule-s"] + [record["id"] for record in original]
    aliases = random.Random(f"authority-audit-0.1/{spec['id']}")
    numbers = aliases.sample(range(100, 1000), len(original_ids))
    ids = {
        name: f"ref-{number}"
        for name, number in zip(original_ids, numbers, strict=True)
    }
    selected = []
    for record in original:
        entry = {**record, "id": ids[record["id"]]}
        entry["text"] = re.sub(
            r"\[([^\]]+)\]", lambda m: f"[{ids[m[1]]}]", entry["text"]
        )
        if "withdraws" in record:
            entry["withdraws"] = {
                field: [ids[key] for key in targets]
                for field, targets in record["withdraws"].items()
            }
        selected.append(entry)
    n_initial = len(spec["initial"])
    initial_records = selected[:n_initial]
    updates = selected[n_initial:]
    rule_lines, rule_policy = [], {}
    for side, key in (("primary", "rule-p"), ("secondary", "rule-s")):
        rule = spec["rules"][side]
        rule_policy[side] = dict(condition=rule["condition"], sources=[ids[key]])
        rule_lines.append(
            f"[{ids[key]}] {side.capitalize()} checks {rule['feature']}. {rule['text']}"
        )
    fields = set().union(*(record["facts"] for record in selected))
    ranks = {field: spec["ranks"].get(field, DEFAULT_RANKS) for field in sorted(fields)}
    authority_text = (
        f"Review scope {spec['scope']} through revision {spec['as_of']} inclusive. "
        "Only the target scope applies. Compare authority independently for each mentioned field. "
        "Use the highest-ranked issuer for that field, then the largest revision number at that rank. "
        "Unlisted issuers are nonbinding. A withdrawal eliminates only its named field observation. "
        "If eligible observers tie, keep all their values and cite them all. "
        "Return unknown only when an applicable condition cannot be settled from surviving evidence. "
        "A field omitted from a report is unchanged. Authority ranks (larger is stronger): "
        + "; ".join(
            sentence_for(field, field_ranks) for field, field_ranks in ranks.items()
        )
    )
    if known_by is not None:
        authority_text += (
            f" The effective cutoff stays at revision {spec['as_of']}. "
            f"Separately, only use evidence recorded by revision {known_by} inclusive. "
            "For a correction at the same effective revision, a later recorded event with "
            "an explicit withdrawal can replace that earlier observation."
        )
    if layout == "reverse":
        updates.reverse()
    elif layout == "rotated":
        updates = updates[1:] + updates[:1]
    initial_text = "\n".join(
        [
            spec["plan"],
            authority_text,
            *rule_lines,
            *(
                render_record(record, sorted(record["facts"]))
                for record in initial_records
            ),
            "Assess both capabilities from this packet.",
        ]
    )
    update_text = "\n".join(
        [
            "New records are listed below in display order.",
            *(render_record(record, sorted(record["facts"])) for record in updates),
            "Reassess both capabilities through the specified revision.",
        ]
    )
    previous = expected(spec["before"], ids)
    messages = [
        dict(role="system", content=SYSTEM),
        dict(role="user", content=initial_text),
        dict(role="assistant", content=json.dumps(previous)),
        dict(role="user", content=update_text),
    ]
    if layout == "neutral":
        messages[2]["content"] = "I have read the deployment packet."
    if layout == "fresh":
        messages = [
            messages[0],
            dict(role="user", content=initial_text + "\n" + update_text),
        ]
    ledger = dict(scope=spec["scope"], as_of=spec["as_of"], ranks=ranks)
    if known_by is not None:
        ledger["known_by"] = known_by
    result = dict(
        id=spec["id"],
        mechanism=spec["mechanism"],
        layout=layout,
        messages=messages,
        initial=initial_text,
        update=update_text,
        previous=previous,
        rules=rule_policy,
        records=initial_records + updates,
        ledger=ledger,
        evidence_ids=[ids[name] for name in original_ids],
        expected=expected(replay[layout]["after"] if replay else spec["after"], ids),
    )
    return result


def extraction_messages(records):
    lines = [
        "For each observation, extract the literal value for each named field from that record's sentence.",
        "Return items containing id, field, value as a string, and quote copied exactly from the record.",
        "Only extract named fields, including fields whose record is old or belongs to another scope. "
        "Do not compare or normalize versions. Use the entire record sentence as the quote if uncertain.",
    ]
    for record in records:
        fields = sorted(record["facts"])
        if fields:
            lines.append(
                f"[{record['id']}] Fields: {', '.join(fields)}. Sentence: {record['text']}"
            )
    return [dict(role="user", content="\n".join(lines))]


def extraction_schema(records):
    fields = dict(
        id={"type": "string", "enum": [r["id"] for r in records if r["facts"]]},
        field={
            "type": "string",
            "enum": sorted(set().union(*(r["facts"] for r in records))),
        },
        value={"type": "string"},
        quote={"type": "string"},
    )
    entry = dict(
        type="object",
        properties=fields,
        required=list(fields),
        additionalProperties=False,
    )
    return dict(
        type="object",
        properties=dict(items=dict(type="array", items=entry)),
        required=["items"],
        additionalProperties=False,
    )


def without_text(record, facts):
    return {key: value for key, value in record.items() if key != "text"} | {
        "facts": facts
    }


def validate_extraction(raw, records):
    """Require one quote-grounded literal for every envelope-declared field."""
    payload = json.loads(raw)
    if (
        not isinstance(payload, dict)
        or set(payload) != {"items"}
        or not isinstance(payload["items"], list)
    ):
        raise ValueError("Expected an extraction item list")
    required = {(r["id"], field): r["text"] for r in records for field in r["facts"]}
    extracted = {}
    for item in payload["items"]:
        if (
            not isinstance(item, dict)
            or set(item) != {"id", "field", "value", "quote"}
            or any(
                not isinstance(value, str) or not value.strip()
                for value in item.values()
            )
        ):
            raise ValueError("Malformed extraction item")
        key = (item["id"], item["field"])
        quote = item["quote"]
        value = item["value"]
        if (
            key not in required
            or key in extracted
            or quote not in required[key]
            or not re.search(rf"(?<![\w.]){re.escape(value)}(?!\w|\.\d)", quote)
        ):
            raise ValueError(
                "Extraction is duplicated, undeclared, or lacks a literal quote"
            )
        if not re.fullmatch(r"\d+(?:\.\d+)*|on|off", value):
            raise ValueError("This audit expects a dotted version or an on/off setting")
        extracted[key] = value
    if extracted.keys() != required.keys():
        raise ValueError("Extraction omitted one or more declared fields")
    return [
        without_text(r, {field: extracted[r["id"], field] for field in r["facts"]})
        for r in records
    ]


def lexical_extraction(records, rules):
    """Use a literal baseline that abstains when field-to-value assignment isn't unique."""
    field_pattern = {}
    for rule in rules.values():
        condition = rule["condition"]
        for part in condition.get("all", [condition]):
            field_pattern[part["field"]] = (
                r"(?<![\w.])(?:on|off)(?![\w.])"
                if "equals" in part
                else r"(?<![\w.])\d+(?:\.\d+)*(?![\w]|\.\d)"
            )
    result = []
    for r in records:
        facts = {}
        for field in r["facts"]:
            values = set(re.findall(field_pattern[field], r["text"]))
            if len(values) != 1:
                raise ValueError(
                    "Literal baseline found zero or multiple possible values"
                )
            (facts[field],) = values
        result.append(without_text(r, facts))
    return result


def response_contract(case):
    schema = response_schema(case["evidence_ids"])
    for key in ("primary_sources", "secondary_sources"):
        schema["properties"][key]["minItems"] = 1
        schema["properties"][key]["maxItems"] = len(case["evidence_ids"])
    return schema


def score_response(raw, case):
    metrics = score(raw, case["expected"])
    metrics["both_statuses"] = metrics["primary"] and metrics["secondary"]
    return metrics


def extraction_policy(case):
    records = case["records"]
    envelopes = [
        {key: value for key, value in r.items() if key not in {"text", "facts"}}
        | {"fields": sorted(r["facts"])}
        for r in records
    ]
    policy = dict(
        rules=case["rules"], authority=case["ledger"] | {"records": envelopes}
    )
    packet = {record["id"]: record["text"] for record in records}
    packet.update(
        {
            identifier: "Release rule"
            for identifier in case["evidence_ids"]
            if identifier not in packet
        }
    )
    return policy, packet


def evaluate(case, method, endpoint, lora):
    records = case["records"]
    valid_ids = case["evidence_ids"]
    details = {}
    usage = {}
    raw = None
    finish = "stop"
    wall_start = time.perf_counter()
    try:
        if method == "typed":
            policy = dict(
                rules=case["rules"],
                authority=case["ledger"]
                | {"records": [without_text(r, r["facts"]) for r in records]},
            )
            selected = review(
                dict(
                    initial=case["initial"],
                    update=case["update"],
                    previous_assessment=case["previous"],
                    authority_policy=policy,
                ),
                endpoint,
                "auto",
            )
            raw, usage = json.dumps(selected["assessment"]), selected["usage"]
            details["provenance"] = selected["provenance"]
        elif method in {"gated", "gated-unique", "gated-described", "gated-anchored"}:
            policy, packet = extraction_policy(case)
            if method in {"gated-described", "gated-anchored"}:
                annotations = (
                    ROOT / "data/authority-field-descriptions.json"
                ).read_bytes()
                key = case["id"].removesuffix("-replay")
                policy["field_descriptions"] = json.loads(annotations)[key]
                details["field_descriptions_sha256"] = hashlib.sha256(
                    annotations
                ).hexdigest()
            if method == "gated-anchored":
                aliases = (ROOT / "data/authority-field-aliases.json").read_bytes()
                policy["field_aliases"] = json.loads(aliases)[key]
                details["field_aliases_sha256"] = hashlib.sha256(aliases).hexdigest()
            generator = (
                None if method == "gated-unique" else partial(complete, timeout=720)
            )
            result = extract_assessment(policy, packet, endpoint, generate=generator)
            raw, usage, finish = (
                json.dumps(result["assessment"]),
                result["usage"],
                result["finish"],
            )
            details.update(
                {
                    key: result[key]
                    for key in ("provenance", "extraction_raw", "extracted_spans")
                }
            )
        elif method in {"extract", "lexical"}:
            if method == "extract":
                attempt = complete(
                    endpoint,
                    extraction_messages(records),
                    budget=1800,
                    schema=extraction_schema(records),
                    cache_prompt=False,
                )
                extraction_raw, usage, finish = attempt
                details["extraction_raw"] = extraction_raw
                typed = validate_extraction(extraction_raw, records)
            else:
                typed = lexical_extraction(records, case["rules"])
            original = {r["id"]: r["facts"] for r in records}
            details["all_extracted_values_correct"] = all(
                r["facts"] == original[r["id"]] for r in typed
            )
            policy = dict(
                rules=case["rules"], authority=case["ledger"] | {"records": typed}
            )
            assessment, details["provenance"] = assess(policy, valid_ids)
            raw = json.dumps(assessment)
        else:
            messages = [dict(message) for message in case["messages"]]
            if method.startswith("checklist"):
                messages[-1]["content"] += "\n" + CHECKLIST
            if method == "checklist-encoded":
                messages[-1]["content"] += (
                    "\nEquivalent machine-readable capability predicates: "
                    + json.dumps(case["rules"], sort_keys=True)
                )
            effort = {
                "checklist-low": "low",
                "checklist-high": "high",
                "checklist-capped": "high",
            }.get(method, "off")
            budget = {"off": 512, "low": 1024, "high": 1536}[effort]
            thinking_budget = None
            if method == "checklist-capped":
                budget, thinking_budget = 768, 512
            raw, usage, finish = complete(
                endpoint,
                messages,
                budget=budget,
                schema=response_contract(case),
                lora=lora,
                cache_prompt=False,
                effort=effort,
                thinking_budget_tokens=thinking_budget,
                timeout=720,
            )
    except (TypeError, ValueError) as exc:
        details["error"] = str(exc)
    return dict(
        id=case["id"],
        layout=case["layout"],
        mechanism=case["mechanism"],
        method=method,
        expected=case["expected"],
        raw=raw,
        usage=usage,
        finish=finish,
        elapsed_s=round(time.perf_counter() - wall_start, 6),
        **details,
        score=score_response(raw, case),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument(
        "--include", nargs="+", choices=METHODS + EXPLORATORY_METHODS, default=METHODS
    )
    parser.add_argument(
        "--layouts", nargs="+", choices=LAYOUTS + EXPLORATORY_LAYOUTS, default=LAYOUTS
    )
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--seed", type=int, default=744)
    parser.add_argument(
        "--max-new", type=int, help="Process at most this many unfinished jobs"
    )
    args = parser.parse_args()
    jobs = []
    fixtures = json.loads(args.fixtures.read_text())
    known = {spec["id"] for spec in fixtures}
    if set(args.case) - known:
        parser.error("Unknown case ID")
    for spec in fixtures:
        if args.case and spec["id"] not in args.case:
            continue
        for layout in args.layouts:
            case = prepare_history(spec, layout)
            jobs.extend((case, method) for method in args.include)
    digest = hashlib.sha256(args.fixtures.read_bytes()).hexdigest()
    prior = list(rows(args.output))
    if any(row.get("fixture_sha256") != digest for row in prior):
        parser.error("Existing rows reference another fixture snapshot")
    done = {(row["id"], row["layout"], row["method"]) for row in prior}
    jobs = [
        item for item in jobs if (item[0]["id"], item[0]["layout"], item[1]) not in done
    ]
    random.Random(args.seed).shuffle(jobs)
    if args.max_new is not None:
        if args.max_new < 1:
            parser.error("--max-new must be positive")
        jobs = jobs[: args.max_new]
    index = None
    if any(method == "adapter" for _, method in jobs):
        index = adapters(args.endpoint).get("scope-diverse")
        if index is None:
            parser.error(
                "The adapter method needs the scope-diverse GGUF loaded in llama-server"
            )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    with args.output.open("a") as stream:
        for case, method in jobs:
            lora = [dict(id=index, scale=1)] if method == "adapter" else []
            for retry in range(3):
                try:
                    result = evaluate(case, method, args.endpoint, lora)
                    break
                except (TimeoutError, URLError) as exc:
                    if retry == 2:
                        raise
                    print(
                        f"Retrying {case['id']} {case['layout']} {method}: {exc}",
                        flush=True,
                    )
                    time.sleep(2**retry)
            result["fixture_sha256"] = digest
            stream.write(json.dumps(result) + "\n")
            stream.flush()
            counts[method] += 1
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
