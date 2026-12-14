"""Probe support revisions under a different output contract."""

import argparse
import json
from pathlib import Path

from audit import examples as audit_examples
from benchmark import parse, score

SCHEMA_NOTE = """Return JSON with this contract:
{"edge":{"state":"supported|unsupported|uncertain","sources":["ID"]},"core":{"state":"supported|unsupported|uncertain","sources":["ID"]},"gate":"approve|hold|verify"}
Edge corresponds to the primary capability and core to the secondary capability. Approve if both are supported. Hold if either is unsupported. Verify otherwise. Give the release note and the governing inventory ID in each sources array."""
STATUS = {"yes": "supported", "no": "unsupported", "unknown": "uncertain"}
ACTION = {"proceed": "approve", "blocked": "hold", "needs_evidence": "verify"}


def encode(answer):
    return {
        "edge": {
            "state": STATUS[answer["primary"]],
            "sources": answer["primary_sources"],
        },
        "core": {
            "state": STATUS[answer["secondary"]],
            "sources": answer["secondary_sources"],
        },
        "gate": ACTION[answer["decision"]],
    }


def respecify(case):
    messages = [dict(m) for m in case["messages"]]
    system = messages[0]["content"].split("Return one JSON object", 1)[0]
    messages[0]["content"] = system + SCHEMA_NOTE
    messages[2]["content"] = json.dumps(encode(json.loads(messages[2]["content"])))
    return dict(case, messages=messages)


def interpret(raw):
    obj = parse(raw)
    if obj is None or set(obj) != {"edge", "core", "gate"}:
        return None
    reverse_status = {value: key for key, value in STATUS.items()}
    reverse_action = {value: key for key, value in ACTION.items()}
    try:
        p, s = obj["edge"], obj["core"]
        if set(p) != {"state", "sources"} or set(s) != {"state", "sources"}:
            return None
        return json.dumps(
            dict(
                primary=reverse_status[p["state"]],
                secondary=reverse_status[s["state"]],
                decision=reverse_action[obj["gate"]],
                primary_sources=p["sources"],
                secondary_sources=s["sources"],
            )
        )
    except (KeyError, TypeError):
        return None


def evaluate(model, tokenizer, records, output, name):
    import torch

    from train import render

    with output.open("w") as f, torch.inference_mode():
        model.eval()
        tokenizer.padding_side = "left"
        for i in range(0, len(records), 8):
            batch_records = records[i : i + 8]
            batch = tokenizer(
                [render(tokenizer, case) for case in batch_records],
                padding=True,
                return_tensors="pt",
                add_special_tokens=False,
                return_token_type_ids=False,
            ).to("cuda")
            generated = model.generate(
                **batch,
                do_sample=False,
                max_new_tokens=210,
                pad_token_id=tokenizer.pad_token_id,
            )
            raw_out = tokenizer.batch_decode(
                generated[:, batch.input_ids.shape[1] :], skip_special_tokens=True
            )
            for case, raw in zip(batch_records, raw_out):
                parsed = interpret(raw.strip())
                row = dict(
                    id=case["id"],
                    parent=case["parent"],
                    family=case["family"],
                    split=case["split"],
                    change=case["change"],
                    layout=case.get("layout"),
                    mode=name,
                    effort="off",
                    raw=parsed,
                    raw_contract=raw.strip(),
                    expected=case["answer"],
                    old_contract=set(parse(raw.strip()) or {}) == set(case["answer"]),
                    score=score(parsed, case["answer"]),
                )
                f.write(json.dumps(row) + "\n")
            f.flush()


def main():
    import torch
    from peft import get_peft_model_state_dict, set_peft_model_state_dict
    from safetensors.torch import load_file
    from transformers import AutoTokenizer

    from train import BASE, REVISION, add_adapter, datasets, get_model

    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--pilot", type=Path)
    parser.add_argument("--control", type=Path)
    parser.add_argument("--scope-diverse", type=Path)
    parser.add_argument("--skip-base", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    _, validation = datasets()
    subset = [
        row
        for row in validation
        if row["split"] == "test" and row.get("layout") == "late"
    ]
    examples = [respecify(c) for c in subset + list(audit_examples())]
    tokenizer = AutoTokenizer.from_pretrained(
        BASE, revision=REVISION, subfolder="tokenizer-compat"
    )
    model = get_model()
    if not args.skip_base:
        evaluate(
            model, tokenizer, examples, args.output / "transfer-base.jsonl", "base"
        )
    add_adapter(model)
    for name, path in (
        ("tuned", args.pilot),
        ("format-only", args.control),
        ("scope-diverse", args.scope_diverse),
    ):
        if not path or not path.is_file():
            continue
        state = load_file(path)
        info = set_peft_model_state_dict(model, state)
        reloaded = get_peft_model_state_dict(model)
        if info.unexpected_keys or set(reloaded) != set(state):
            raise RuntimeError(f"Unexpected PEFT state for {name}")
        if any(
            not torch.equal(tensor.cpu(), state[key])
            for key, tensor in reloaded.items()
        ):
            raise RuntimeError(f"Saved state differs after loading {name}")
        evaluate(
            model, tokenizer, examples, args.output / f"transfer-{name}.jsonl", name
        )


if __name__ == "__main__":
    main()
