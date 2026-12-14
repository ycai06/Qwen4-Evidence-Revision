"""Train and evaluate Qwen4 LoRA on the frozen evidence-revision pilot."""

import argparse
import json
import random
import time
from pathlib import Path

import torch
from accelerate import init_empty_weights
from peft import (
    LoraConfig,
    get_peft_model_state_dict,
    inject_adapter_in_model,
    set_peft_model_state_dict,
)
from safetensors.torch import load_file, save_file
from transformers import AutoConfig, AutoTokenizer, Qwen4MoeForConditionalGeneration

from audit import examples as audit_examples
from benchmark import (
    FAMILIES,
    SYSTEM,
    availability,
    cases,
    gold,
    messages_for,
    release_card,
    score,
    version,
)
from ledger import ledger_cases
from multi_update import sample_balanced

BASE = "Qwen/Qwen4-35B-A3B"
REVISION = "c93e56b88723044caa5fb44d752795e41f7a0cc8"


def get_model():
    config = AutoConfig.from_pretrained(BASE, revision=REVISION)
    with init_empty_weights():
        skeleton = Qwen4MoeForConditionalGeneration(config)
    embeddings = [
        name for name, _ in skeleton.named_modules() if name.endswith("ngram_embedding")
    ]
    del skeleton
    if not embeddings:
        raise RuntimeError("Expected CPU-placeable n-gram embeddings")
    model = Qwen4MoeForConditionalGeneration.from_pretrained(
        BASE,
        revision=REVISION,
        dtype=torch.bfloat16,
        device_map="cpu",
        use_kernels=False,
        experts_implementation="grouped_mm",
    )
    kept = {name: model.get_submodule(name) for name in embeddings}
    for name in kept:
        model.set_submodule(name, torch.nn.Identity())
    model.to("cuda")
    for name, module in kept.items():
        model.set_submodule(name, module)
    model.requires_grad_(False)
    return model


def add_adapter(model):
    targets = [
        name
        for name, module in model.named_modules()
        if "language_model" in name
        and name.endswith((".q_proj", ".v_proj"))
        and isinstance(module, torch.nn.Linear)
    ]
    if not targets:
        raise RuntimeError("No attention projections found")
    config = LoraConfig(
        r=8,
        lora_alpha=16,
        target_modules=targets,
        bias="none",
        task_type="CAUSAL_LM",
        base_model_name_or_path=BASE,
        revision=REVISION,
    )
    inject_adapter_in_model(config, model)
    trainable = [p for p in model.parameters() if p.requires_grad]
    for param in trainable:
        param.data = param.data.float()
    print("trainable", sum(p.numel() for p in trainable), flush=True)
    return config, trainable


def render(tokenizer, case, mode="stock"):
    return tokenizer.apply_chat_template(
        messages_for(case, mode),
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
        reasoning_effort="off",
    )


def training_batch(tokenizer, records):
    ids, labels = [], []
    for case in records:
        prompt = tokenizer.encode(render(tokenizer, case), add_special_tokens=False)
        answer = tokenizer.encode(
            json.dumps(case["answer"], separators=(",", ":")), add_special_tokens=False
        )
        answer.append(tokenizer.convert_tokens_to_ids("<|im_end|>"))
        ids.append(prompt + answer)
        labels.append([-100] * len(prompt) + answer)
    width = max(map(len, ids))

    def pad(sequences, fill):
        return torch.tensor(
            [item + [fill] * (width - len(item)) for item in sequences], device="cuda"
        )

    return dict(
        input_ids=pad(ids, tokenizer.pad_token_id),
        labels=pad(labels, -100),
        attention_mask=pad([[1] * len(item) for item in ids], 0),
    )


@torch.inference_mode()
def evaluate(model, tokenizer, examples, output, mode):
    model.eval()
    tokenizer.padding_side = "left"
    with output.open("w") as f:
        for i in range(0, len(examples), 8):
            group = examples[i : i + 8]
            batch = tokenizer(
                [render(tokenizer, case, mode) for case in group],
                padding=True,
                return_tensors="pt",
                add_special_tokens=False,
                return_token_type_ids=False,
            ).to("cuda")
            start = time.monotonic()
            generated = model.generate(
                **batch,
                do_sample=False,
                max_new_tokens=210,
                pad_token_id=tokenizer.pad_token_id,
            )
            elapsed = time.monotonic() - start
            outputs = tokenizer.batch_decode(
                generated[:, batch.input_ids.shape[1] :], skip_special_tokens=True
            )
            for case, raw in zip(group, outputs):
                row = dict(
                    id=case["id"],
                    parent=case["parent"],
                    split=case["split"],
                    family=case["family"],
                    layout=case.get("layout"),
                    change=case["change"],
                    scope=case.get("scope"),
                    mode=mode,
                    effort="off",
                    expected=case["answer"],
                    raw=raw.strip(),
                    score=score(raw.strip(), case["answer"]),
                    batch_seconds=elapsed,
                )
                f.write(json.dumps(row) + "\n")
            f.flush()
    print("evaluated", output, len(examples), flush=True)


def datasets():
    rng = random.Random(42)
    short = list(cases())
    by_layout = {
        layout: list(
            ledger_cases(
                short,
                FAMILIES,
                version,
                availability,
                release_card,
                gold,
                SYSTEM,
                layout=layout,
                padding=padding,
            )
        )
        for layout, padding in (("early", 0), ("middle", 4), ("late", 12))
    }
    train = [case for case in short if case["split"] == "train"]
    train += [
        case
        for i, layouts in enumerate(by_layout.values())
        for j, case in enumerate(layouts)
        if case["split"] == "train" and j % 3 == i
    ]
    rng.shuffle(train)
    evaluation = []
    for family in ("sqlite", "go", "rust"):
        for change in ("flip", "stable", "unknown"):
            groups = {}
            # Use matching conversations for baseline and tuned; keep all three sibling outcomes together.
            for layout, group in [("short", short), ("late", by_layout["late"])]:
                pool = [
                    c for c in group if c["family"] == family and c["change"] == change
                ]
                parents = sorted({c["parent"] for c in pool})
                selected = set(random.Random(f"{family}-{layout}").sample(parents, 6))
                groups[layout] = [c for c in pool if c["parent"] in selected]
            evaluation.extend(groups["short"] + groups["late"])
    assert {c["family"] for c in train}.isdisjoint(c["family"] for c in evaluation)
    return train, evaluation


def save_adapter(model, config, out):
    config.save_pretrained(out)
    state = get_peft_model_state_dict(model)
    save_file(
        {name: p.detach().cpu().contiguous() for name, p in state.items()},
        str(out / "adapter_model.safetensors"),
    )


def formatting_example(case):
    answer = case["answer"]
    primary = ", ".join(answer["primary_sources"])
    secondary = ", ".join(answer["secondary_sources"])
    provided = (
        f"The validated primary capability status is {answer['primary']}. "
        f"Its approved source IDs are {primary}. "
        f"The validated secondary capability status is {answer['secondary']}. "
        f"Its approved source IDs are {secondary}. "
        f"The validated deployment decision is {answer['decision']}. "
        "Transcribe these fields into the specified JSON object without recomputing them."
    )
    return dict(
        case,
        messages=[
            dict(
                role="system",
                content=(
                    "The user supplies five validated fields. Return their values in one JSON object with keys "
                    "primary, secondary, decision, primary_sources, secondary_sources. Do not add prose."
                ),
            ),
            dict(role="user", content=provided),
        ],
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument(
        "--steps",
        type=int,
        default=0,
        help="Stop after this many training steps; 0 trains a full epoch",
    )
    parser.add_argument(
        "--format-only",
        action="store_true",
        help="Match the LoRA targets and answers with transcription-only prompts",
    )
    parser.add_argument("--skip-base", action="store_true")
    parser.add_argument("--scope-diversity", action="store_true")
    parser.add_argument("--scope-reference", type=Path)
    parser.add_argument("--scope-eval", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(42)
    tokenizer = AutoTokenizer.from_pretrained(
        BASE, revision=REVISION, subfolder="tokenizer-compat"
    )
    train, evaluation = datasets()
    scope_eval = sample_balanced(("go", "rust"), 2, 829) if args.scope_eval else []
    if args.scope_diversity:
        rng = random.Random(42)
        train = train[:432] + sample_balanced(("python", "postgresql", "git"), 12, 524)
        rng.shuffle(train)
    print("examples", len(train), len(evaluation), flush=True)
    model = get_model()
    audit = list(audit_examples())
    if scope_eval:
        evaluate(
            model,
            tokenizer,
            scope_eval,
            args.out / "scope-base-checklist.jsonl",
            "checklist",
        )
    if not args.skip_base:
        evaluate(model, tokenizer, evaluation, args.out / "base-stock.jsonl", "stock")
        evaluate(
            model, tokenizer, evaluation, args.out / "base-checklist.jsonl", "checklist"
        )
        evaluate(model, tokenizer, audit, args.out / "audit-base-stock.jsonl", "stock")
        evaluate(
            model,
            tokenizer,
            audit,
            args.out / "audit-base-checklist.jsonl",
            "checklist",
        )
    if args.format_only:
        train = [formatting_example(case) for case in train]
    config, trainable = add_adapter(model)
    if scope_eval and args.scope_reference:
        initial = {
            key: tensor.detach().cpu().clone()
            for key, tensor in get_peft_model_state_dict(model).items()
        }
        reference = load_file(args.scope_reference)
        if reference.keys() != initial.keys():
            raise ValueError("Reference adapter does not use the same weights")
        set_peft_model_state_dict(model, reference)
        evaluate(
            model, tokenizer, scope_eval, args.out / "scope-v1-stock.jsonl", "stock"
        )
        set_peft_model_state_dict(model, initial)
    model.train()
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    torch.cuda.empty_cache()
    optimizer = torch.optim.AdamW(trainable, lr=1e-4)
    for step, i in enumerate(range(0, len(train), args.batch_size), 1):
        optimizer.zero_grad(set_to_none=True)
        batch = training_batch(tokenizer, train[i : i + args.batch_size])
        loss = model(**batch, use_cache=False).loss
        if not torch.isfinite(loss):
            raise RuntimeError(f"Non-finite loss at step {step}")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(trainable, 1.0, error_if_nonfinite=True)
        optimizer.step()
        if step == 1 or step % 10 == 0:
            print(
                step,
                round(loss.item(), 6),
                round(torch.cuda.max_memory_allocated() / 2**30, 2),
                flush=True,
            )
        if step % 20 == 0:
            save_adapter(model, config, args.out / "adapter")
        if args.steps and step >= args.steps:
            break
    save_adapter(model, config, args.out / "adapter")
    model.gradient_checkpointing_disable()
    evaluate(model, tokenizer, evaluation, args.out / "tuned-stock.jsonl", "stock")
    evaluate(
        model, tokenizer, evaluation, args.out / "tuned-checklist.jsonl", "checklist"
    )
    evaluate(model, tokenizer, audit, args.out / "audit-tuned-stock.jsonl", "stock")
    evaluate(
        model, tokenizer, audit, args.out / "audit-tuned-checklist.jsonl", "checklist"
    )

    if scope_eval:
        evaluate(
            model, tokenizer, scope_eval, args.out / "scope-tuned-stock.jsonl", "stock"
        )
        evaluate(
            model,
            tokenizer,
            scope_eval,
            args.out / "scope-tuned-checklist.jsonl",
            "checklist",
        )


if __name__ == "__main__":
    main()
