"""Review a deployment evidence packet through the local Qwen4 endpoint."""

import argparse
import json
from pathlib import Path

from authority import assess as assess_authority
from authority_extract import extract_assessment
from benchmark import LABELS, RESPONSE_SCHEMA, SYSTEM, decision, parse
from conditions import review_policy
from context_budget import verify_budget
from inventory import compile_prompt, structured_assessment
from shortlist import complete, evidence_prompt, plan_lines, records

REVIEW_SYSTEM = SYSTEM.replace(
    "The latest authoritative inventory supersedes any earlier inventory.",
    "Use the evidence authority rules specified in the initial plan. "
    "If authority is unclear and it affects availability, use unknown.",
)


def source_limit(spec):
    limit = spec.get("max_sources", 2)
    if type(limit) is not int or not 2 <= limit <= 5:
        raise ValueError("max_sources must be an integer from 2 through 5")
    return limit


def output_contract(limit):
    fields = dict(RESPONSE_SCHEMA["properties"])
    for side in ("primary_sources", "secondary_sources"):
        fields[side] = dict(fields[side], maxItems=limit)
    return dict(RESPONSE_SCHEMA, properties=fields)


def prepare(spec):
    for key in ("initial", "update"):
        if not isinstance(spec.get(key), str) or not spec[key].strip():
            raise ValueError(f"{key} must be a nonempty string")
    limit = source_limit(spec)
    system = REVIEW_SYSTEM
    if limit > 2:
        system = system.replace(
            "Cite exactly one release card and the controlling inventory ID for each capability.",
            f"Cite between two and {limit} existing evidence IDs for each capability. Include all release rules and inventory needed for that outcome.",
        )
    messages = [
        dict(role="system", content=system),
        dict(role="user", content=spec["initial"]),
    ]
    previous = spec.get("previous_assessment")
    if previous is not None:
        if not isinstance(previous, dict):
            raise ValueError("previous_assessment must be a JSON object")
        messages.append(dict(role="assistant", content=json.dumps(previous)))
    messages.append(
        dict(
            role="user",
            content=spec["update"] + "\nReassess both capabilities. Return JSON.",
        )
    )
    dossier = {"messages": messages}
    packet = records(messages)
    if len(packet) < 2:
        raise ValueError(
            "Tag release notes and inventory with [evidence-id] at the beginning of their lines"
        )
    return dossier, packet


def adjudicate(raw, packet, governing=None, max_sources=2):
    result = parse(raw)
    if result is None:
        raise ValueError("The model did not return a JSON assessment")
    for i, side in enumerate(("primary", "secondary")):
        if result.get(side) not in ("yes", "no", "unknown"):
            raise ValueError(f"Invalid capability status for {side}")
        citations = result.get(f"{side}_sources")
        if (
            not isinstance(citations, list)
            or not 2 <= len(citations) <= max_sources
            or not all(isinstance(c, str) and c in packet for c in citations)
        ):
            raise ValueError(f"Unverified evidence IDs for {side}")
        if len(set(citations)) != len(citations):
            raise ValueError(f"Duplicate evidence IDs for {side}")
        if governing and governing[i] not in citations:
            raise ValueError(
                f"The {side} capability did not cite the governing inventory record"
            )
    result["decision"] = decision(result["primary"], result["secondary"])
    return result


class MissingUpdateCitation(ValueError):
    pass


def combined_usage(*calls):
    return {
        key: sum(call.get(key, 0) for call in calls)
        for key in ("prompt_tokens", "completion_tokens", "total_tokens")
    }


def check_update_link(result, spec):
    active = spec.get("update_affects_evidence", True)
    if not isinstance(active, bool):
        raise ValueError("update_affects_evidence must be true or false")
    if not active:
        return
    update_records = records([{"role": "user", "content": spec["update"]}])
    cited = set(result["primary_sources"] + result["secondary_sources"])
    if not update_records.keys() & cited:
        raise MissingUpdateCitation(
            "Neither capability cited a record from the confirmed evidence update"
        )


def run(spec, endpoint, mode):
    dossier, packet = prepare(spec)
    limit = source_limit(spec)
    schema = output_contract(limit)
    context = spec.get("context_tokens")
    if context is not None and (type(context) is not int or context <= 0):
        raise ValueError("context_tokens must be a positive integer")

    def generate(messages, schema):
        if context is not None:
            verify_budget(endpoint, messages, context, 384)
        return complete(endpoint, messages, schema=schema, timeout=300)

    extract_values = spec.get("extract_authority_values", False)
    if not isinstance(extract_values, bool) or (
        extract_values and "authority_policy" not in spec
    ):
        raise ValueError("extract_authority_values requires an authority policy")
    if "authority_policy" in spec:
        if (
            "policy" in spec
            or "governing_evidence" in spec
            or spec.get("structured_inventory")
        ):
            raise ValueError(
                "authority_policy cannot be combined with another evidence selection policy"
            )
        policy = spec["authority_policy"]
        if extract_values:

            def generate_values(endpoint, messages, **options):
                if context is not None:
                    verify_budget(endpoint, messages, context, options["budget"])
                return complete(endpoint, messages, **options)

            result = extract_assessment(
                policy, packet, endpoint, generate=generate_values
            )
            method = "scoped-authority-extraction"
        else:
            assessment, provenance = assess_authority(policy, packet)
            result = dict(
                assessment=assessment,
                provenance=provenance,
                usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                finish="stop",
            )
            method = "scoped-authority-policy"
        assessment = result["assessment"]
        ids = sorted(
            set(assessment["primary_sources"] + assessment["secondary_sources"])
        )
        authority = policy["authority"]
        window = {
            key: authority[key]
            for key in ("scope", "as_of", "known_by")
            if key in authority
        }
        return dict(
            result,
            method=method,
            authority_window=window,
            cited_records={key: packet[key] for key in ids},
        )
    if "policy" in spec:
        assessment = review_policy(spec["policy"], packet)
        check_update_link(assessment, spec)
        ids = sorted(
            set(assessment["primary_sources"] + assessment["secondary_sources"])
        )
        return dict(
            assessment=assessment,
            cited_records={key: packet[key] for key in ids},
            method="encoded-release-rules",
            usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            finish="stop",
        )
    has_policy = spec.get("structured_inventory", False)
    if not isinstance(has_policy, bool):
        raise ValueError("structured_inventory must be true or false")
    supplied = spec.get("governing_evidence")
    if mode == "auto" and has_policy and supplied is None:
        deterministic = structured_assessment(dossier, packet, plan_lines(dossier))
        if deterministic is not None:
            check_update_link(deterministic, spec)
            source_ids = sorted(
                set(
                    deterministic["primary_sources"]
                    + deterministic["secondary_sources"]
                )
            )
            return dict(
                assessment=deterministic,
                cited_records={key: packet[key] for key in source_ids},
                method="structured-record-evaluation",
                usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                finish="stop",
            )
    resolved = (
        compile_prompt(dossier, packet, plan_lines(dossier))
        if mode == "auto" and has_policy
        else None
    )
    messages, winners = resolved if resolved else (dossier["messages"], None)
    governing = [w.evidence_id for w in winners] if winners else None
    method = "resolved-inventory" if resolved else "full-context"
    if supplied is not None:
        messages = evidence_prompt(dossier, supplied, limit)
        if messages is None:
            raise ValueError(
                f"governing_evidence must identify between two and {limit} existing evidence IDs for each capability"
            )
        messages[-1]["content"] += (
            "\nCite all listed records for the capability to which they are assigned."
        )
        method = "supplied-evidence"
    raw, usage, finish = generate(messages, schema)
    result = adjudicate(raw, packet, governing, limit)
    try:
        check_update_link(result, spec)
    except MissingUpdateCitation:
        if mode != "auto" or method != "full-context":
            raise
        new_ids = sorted(records([{"role": "user", "content": spec["update"]}]))
        if not new_ids:
            raise
        repaired = [dict(message) for message in messages]
        repaired[-1]["content"] += (
            "\nYour citations must include the applicable confirmed update from "
            + ", ".join(f"[{key}]" for key in new_ids)
            + ". Keep earlier evidence for a capability the update does not change."
        )
        raw, retry_usage, finish = generate(repaired, schema)
        usage = combined_usage(usage, retry_usage)
        result = adjudicate(raw, packet, governing, limit)
        check_update_link(result, spec)
    if supplied and any(
        sorted(supplied[key]) != result[key]
        for key in supplied
        if key in ("primary_sources", "secondary_sources")
    ):
        raise ValueError("The model did not cite the supplied governing evidence")
    if method == "full-context" and mode == "auto":
        verification_prompt = evidence_prompt(dossier, result, limit)
        verification_prompt[0] = dict(
            role="system",
            content=(
                "Reassess each capability from the provided release note and inventory only. "
                "Use yes if the capability is available, no if it is unavailable, and unknown if "
                'the supplied evidence does not resolve it. Return only {"primary":"...", "secondary":"..."}.'
            ),
        )
        properties = {"primary": LABELS, "secondary": LABELS}
        status_schema = dict(
            type="object",
            properties=properties,
            required=list(properties),
            additionalProperties=False,
        )
        verification, verification_usage, _ = generate(
            verification_prompt, status_schema
        )
        checked = parse(verification)
        if checked is None or any(
            result[key] != checked.get(key) for key in ("primary", "secondary")
        ):
            raise ValueError(
                "The assessment disagrees with a second reading of its cited evidence"
            )
        method = "full-context-with-evidence-check"
        usage = combined_usage(usage, verification_usage)
    return dict(
        assessment=result,
        cited_records={
            k: packet[k]
            for k in sorted(
                set(result["primary_sources"] + result["secondary_sources"])
            )
        },
        method=method,
        usage=usage,
        finish=finish,
    )


def override_window(spec, as_of, known_by):
    overrides = {
        key: value
        for key, value in {"as_of": as_of, "known_by": known_by}.items()
        if value is not None
    }
    if not overrides:
        return spec
    policy = spec.get("authority_policy")
    if not isinstance(policy, dict) or not isinstance(policy.get("authority"), dict):
        raise ValueError("Window overrides require a scoped authority policy")
    return {
        **spec,
        "authority_policy": {**policy, "authority": policy["authority"] | overrides},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("packet", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--mode", choices=("auto", "full"), default="auto")
    parser.add_argument(
        "--as-of", type=int, help="Override the effective revision cutoff"
    )
    parser.add_argument(
        "--known-by", type=int, help="Override the recorded revision cutoff"
    )
    args = parser.parse_args()
    try:
        spec = override_window(
            json.loads(args.packet.read_text()), args.as_of, args.known_by
        )
        print(
            json.dumps(
                run(spec, args.endpoint, args.mode),
                indent=2,
            )
        )
    except ValueError as exc:
        parser.exit(1, f"Review needs human verification. {exc}\n")
