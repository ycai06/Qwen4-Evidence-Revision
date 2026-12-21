# Qwen4 evidence revision

Can a targeted Qwen4-35B-A3B LoRA update a deployment decision when the controlling evidence changes and preserve conclusions about unaffected components? The study compares stock generation, a checklist prompt, a fresh-context baseline, evidence shortlisting, and LoRA.

[Authority follow-up](docs/authority-results.md) · [Protocol](docs/authority-protocol.md) · [First study](docs/findings.md) · [Adapter card](docs/model-card.md)

The authority follow-up combines a scoped inventory resolver with Qwen4 value extraction. It got the statuses, verdict, and citations right in 33/36 trials on the first cohort and 21/24 on eight other software ecosystems. The same stock Qwen4 checkpoint scored 6/36 and 4/24. These are simulated deployments with explicit evidence authority policies.

## Review scoped evidence

For known release predicates and trusted deployment attestations, the review command resolves scope, revision cutoff, issuer rank, and field-specific withdrawals before it evaluates either capability.

```sh
python3 review.py data/review-authority-example.json
python3 review.py data/review-authority-extraction-example.json
python3 review.py data/review-authority-replay-example.json --known-by 5
```

The first command runs offline with caller-supplied values. The second uses the local Qwen server to select quoted values from governing records. It returns each selected character span, the record provenance for both capabilities, and any unresolved fields. Set `known_by` and give every attestation an `observed_revision` to replay what could have been known at an earlier point while holding the effective cutoff fixed. See the [authority protocol](docs/authority-protocol.md) for the complete input contract and comparison cohorts.

## Reproduce the benchmark

Python 3.10+ is sufficient for dataset generation, tests, and local scoring. Use llama.cpp with the Qwen4 template, or an OpenAI-compatible engine that supports Qwen4's thinking parameters. Set the endpoint if it differs from the example.

```sh
python3 -m unittest discover tests
python3 benchmark.py generate data/cases.jsonl
python3 benchmark.py generate data/ledger-middle.jsonl --layout middle
python3 benchmark.py run runs/new-dev.jsonl --splits dev --limit 4 --modes stock checklist fresh
python3 benchmark.py summarize runs/new-dev.jsonl
python3 audit.py runs/new-audit.jsonl
python3 shortlist.py runs/new-program-test.jsonl --limit 6 --modes stock checklist shortlist
```

- **Short conversations.** Two capability requirements and a follow-up that changes or confirms the production inventory, or makes availability indeterminate. A scripted correct assistant answer controls the earlier decision.
- **Inventory packets.** Unrelated worksheets, staging records, and superseded signed records compete with the controlling record. Sibling outcomes hold the distractors constant. The early, middle, and late conditions place exactly the same controlling record in different positions.
- **Hand-written audit.** Eight cases exercise patch-level backports, stability requirements, edition or configuration constraints, and rollbacks on four additional software families. The audit is held out from training. The small sample is diagnostic.
- **Evidence shortlisting.** A first model call proposes source IDs. The program checks that the IDs appear in the conversation and gives the second call the original records. The shortlisting selector never receives benchmark labels.

Technical facts were paraphrased from the official releases, with source URLs in `data/families.json` and `data/audit.json`. Deployment histories and inventory packets are simulated. The benchmark holds out software families while sharing the task schema. The generated cases are related within each family and inherit the same simple decision logic.

## Train and compare on BF16

`train.py` uses the pinned upstream checkpoint, rank-8 LoRA on text attention query and value projections, and answer-only loss. It keeps the 38 GiB n-gram table on CPU. A 96 GB RTX PRO 6000 with sufficient RAM was the target. See the environment snapshot in the cloud run folder when available.

```sh
python -u train.py runs/new-cloud --batch-size 2
python3 analyze.py runs/new-cloud/{base-stock,base-checklist,tuned-stock,tuned-checklist}.jsonl --output runs/new-cloud/summary.json
```

The LoRA disjoint split uses Python, PostgreSQL, and Git for training, SQLite for development, and Go/Rust for test. Cloud evaluation compares the same cases under the same BF16 setup. Anchor cases from Go and Rust are sampled by parent so each sampled parent contributes all three sibling outcomes. The local GGUF results are a separate precision condition. Comparisons between the local GGUF and cloud BF16 runs should be treated as exploratory.

## Metrics

Strict exact match requires a JSON object, both capability statuses, the correct deploy decision, and the release and inventory citations. The analysis also reports component accuracy, supported decisions, and recoverable fenced JSON so a formatting gain cannot be mistaken for better reasoning. Paired intervals bootstrap scenario parents. They express uncertainty over scenarios in these selected software families. They do not estimate generalization to all software families.

`runs/stable-sweep/status.json` gives the local sweep deadline and progress. The sweep writes predictions incrementally and summaries after each phase. Each JSONL holds raw predictions and expected answers. Local wall time includes queueing on the shared server.

## Related work

- [TRACK](https://arxiv.org/abs/2601.15495) studies how models propagate updated facts through dependent reasoning.
- [LongMemEval](https://arxiv.org/abs/2410.10813) includes knowledge updates and abstention across long conversations.
- [When Reasoning Traces Conflict with Evidence](https://arxiv.org/abs/2610.20805) studies how retained reasoning competes with revised evidence.
- [StateIF](https://arxiv.org/abs/2611.40691) and [CLIF](https://arxiv.org/abs/2612.12404) study how instructions become active, superseded, or revoked.

This study focuses on signed inventory versus conflicting plans and the consequences for downstream decisions. The architecture tests a practical mitigation. Similar work limits broader novelty claims.

## Review a packet from the command line

```sh
python3 review.py data/review-supplied-evidence.json
```

Provide an `initial` plan and an `update`, with each release note and inventory record tagged on its own line as `[record-id]`. An optional `previous_assessment` is replayed as an assistant message. If the governing records are already known, supply their IDs and matching release-note IDs in the `governing_evidence` field. Set `structured_inventory` to true only for packets that follow the signed-inventory record format in this repository.

For confirmed updates, the review requires at least one citation from the update. Use `update_affects_evidence: false` if the follow-up is informational and carries no controlling evidence. The default mode checks a full-context answer against a second reading of the cited records when the program cannot resolve governing inventory. This is a consistency check using the same model. The run outputs include a case where the model repeated a stale citation under both prompts, which motivated the explicit confirmed-update rule. The tool reports its source records and produces no deployment side effects.

`routes.py` is a separate audit of multi-route migration decisions. It compares direct Qwen4 route recommendations with a program that takes the model's inferred capability values and selects the cheapest feasible route. It is designed to isolate policy aggregation errors from evidence interpretation errors.

## Additional controls

The format-only training control uses (the same LoRA targets, answer strings, training IDs, and step count) with prompts that give the answer fields in prose. It isolates the benefit of learning the JSON contract approximately. The two training prompts differ in length and task exposure. The transfer probe keeps the underlying facts and decisions while changing the output keys, enum labels, and prior assistant message. Report transfer separately from the original contract.

`prior_ablation.py` replays matched cases using either the original assistant conclusion or a neutral assistant acknowledgment. This changes the explicit previous answer. It does not test hidden reasoning traces.

The first study window ended December 13, 2026 at 6:10 PM Pacific. The compute record includes the original cloud run and its settled charge.

A scope-diverse follow-up uses `--scope-diversity --scope-eval --scope-reference path/to/first/adapter_model.safetensors` with `train.py`. The new split permits revisions to either component, both, or neither. See the [study protocol](docs/protocol.md) for the comparison and its limitations.

Use `python3 routes.py --packet data/route-example.json` to review a proposed migration with multiple routes. Define capability descriptions, route costs and dependencies, and the release evidence and inventory update. The command returns the least expensive proven-feasible route, or a blocked or verify status if there is no proven-feasible route.

## Quantized adapter evaluation

`gguf_lora.py` converts the study's Q/V-only adapters using the tensor layout of the locally cached Qwen4 GGUF base. It validates the architecture and each adapter matrix against the base shard metadata. The converter requires NumPy and the compatible llama.cpp `gguf-py` package. Start `serve-local.sh` with the converted adapters in `runs/`; their default scales are zero. `local_compare.py` selects an adapter per request, compares it with the same quantized base, and leaves ordinary benchmark requests at scale zero. `trajectories.py` extends the same comparison to four consecutive revisions with either replayed correct prior answers or the model's actual prior answers.

These are separate evaluations from the BF16 training and test runs. An adapter can respond differently when applied to quantized weights.

`python3 review.py data/review-structured-example.json` uses the same CLI with a machine-readable signed ledger. The program can evaluate this exact record format and the stated version rules without calling the model. The signed labels in these test packets are simulated, so the tool does not verify cryptographic signatures.

The first exploratory local sweep crossed a model-server restart. It is archived under `runs/day-02/`. The stable sweep and program comparisons use one server configuration and fresh result files.

`conditional_audit.py` tests combinations of prerequisites such as an interpreter version plus an ABI or a compiler version plus a language edition. The review CLI accepts up to five citations per capability when the packet sets `max_sources`. See [the multi-source review example](data/review-multisource-example.json).

For an explicit rule such as “Rust 1.88 or later **and** edition 2024,” the review CLI can evaluate a caller-supplied `policy` with typed inventory facts and citations. Run `python3 review.py data/review-policy-example.json` for a complete example. Multiple possible values produce an unknown result if they disagree on the capability. Repeated references to the same fact share the same value within each evaluation. This path consumes zero model tokens and requires rules and facts to be encoded by the caller.

A review packet can set `context_tokens` to the configured llama-server limit. The tool measures the rendered tokens and reserves space for the response before inference. For oversized requests, supply the governing evidence explicitly or raise the context limit. The tool does not truncate documents silently.

To use the local launcher on another Linux workstation, set `QWEN4_STUDY_SERVER` to the compatible llama-server executable and `QWEN4_STUDY_WEIGHTS` to the first shard of the Qwen4 GGUF. Set `QWEN4_STUDY_CUDA_LIBRARY` if that binary requires a separate CUDA library directory.

## License

The code in this repository and the three LoRA adapters in `runs/cloud-01/` (original revision, format-only control and scope-diverse) are licensed under [MIT](LICENSE). The adapters are separately distributed low-rank updates; the `Qwen/Qwen4-35B-A3B` base weights are not included and remain under Apache-2.0, see [licenses/](licenses/README.md) for the attribution notice.
