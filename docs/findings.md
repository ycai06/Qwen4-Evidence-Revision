# Qwen4 evidence revision results

## Main findings

| Test | Stock Qwen4 | Checklist prompt | Format-only LoRA | First revision LoRA | Follow-up LoRA |
|---|---:|---:|---:|---:|---:|
| Generated cases on unseen software families | 43/72 | 48/72 | 36/72 | 72/72 | 72/72 |
| Both components can change, or neither can change | — | 14/48 | — | 36/48 | 48/48 |
| Both components changed, subset of prior row | — | 0/12 | — | 5/12 | 12/12 |
| Hand-written audit | 3/8 | 6/8 | 6/8 | 6/8 | 6/8 |
| Alternate-schema generated cases | 13/36 | — | 19/36 | 36/36 | 34/36 |
| Alternate-schema hand-written audit | 7/8 | — | 6/8 | 7/8 | 5/8 |

Counts require the correct decisions and citations. Format-only LoRA produced valid JSON in 70 of the 72 generated cases, giving a control for output formatting. On those same cases it scored fewer fully supported judgments than stock Qwen4. On the hand-written audit, all three adapters and the checklist answered the decision correctly across all eight cases. Most remaining differences came from citing the wrong inventory record.

The follow-up replaced half the training examples with revisions that could apply to either or both components. On the 48 generated scope cases its supported-decision gain over the original adapter was **25 percentage points**, with a scenario-clustered bootstrap interval of **13.0 to 38.6 points**. The hand-written audit did not improve. The follow-up also regressed on that small audit under the alternate output schema.

## Program improvements

In the 12 migration-route cases, the direct model picked the right route 8 times. The same base model paired with a deterministic route selector picked the right route 11 times. Both got every underlying capability status right in 11 cases. This gives one concrete advantage to applying known decision rules in code.

The revised review command combines a recency check, a retry for missing update citations, and a status-only reread of the cited records. It accepted 6 out of 8 hand-written cases with the correct evidence, up from 2 out of 8 under the initial automatic review. It deferred on the rest. That improvement was checked on the audit that informed the implementation. The structured inventory path also supports an exact version-rule evaluation without a model call when supplied the documented record shapes.

## Where the evidence stops

Both generated suites share a task construction, even though software families were held out. The natural-language audit is only eight cases. Its most persistent errors were stale source citations when a new record changed configuration or clarified an ambiguous rollback. An unrelated citation can coexist with the correct final decision, so a decision-only benchmark would have missed this failure pattern.

A quantized-model restart check changed some outputs at temperature zero. Local paired comparisons after the restart run on one model server, with adapter scale controlled per request. The earlier local run is retained as exploratory evidence.

The full [protocol](protocol.md), [live report](../runs/report.md), [chart](../runs/bf16-results.png), [model card](model-card.md), and [compute record](compute.md) accompany the results.

## Local deployment

The same 48-case scope comparison on one quantized model server produced 24/48 supported decisions for stock, 20/48 for the format-only adapter, 32/48 for the first revision adapter, and 48/48 for the follow-up. The stock quantized base and follow-up got the same 5/8 score on the original hand-written audit. This replicates the generated-case improvement at a different weight precision.

The conditional audit combines prerequisites such as runtime identity and package ABI. Stock with a checklist and the revised review program both supported 7/8 cases. The follow-up gave correct capability statuses for all eight, but supported 6/8 after scoring the overall decision and citations. For example, it reported that one capability was unsupported and the other uncertain, then returned needs_evidence even though the stipulated rule required blocked. The program derives this decision from the two capability statuses.

On 12 separate ledger timing pairs, selecting authoritative records in code reduced median prompts from 2,052 to 466 tokens with 24 distractors and from 6,873 to 466 with 112 distractors. The measured median server processing time fell by 54.8% and 82.5%, respectively. Prompt caching was disabled. The differences exclude request queueing and reflect the program's explicit inventory format.

All 48 short rollout revisions were supported by both stock and the first adapter. The follow-up got 47/48. With contradictory ledgers stock scored 7/8 and both adapters scored 8/8. When those two ledgers were expanded to roughly 14,500 tokens by the fourth turn, all three conditions scored 8/8. The long-window revision tests have only two independent histories. These observations do not establish a broad effect of context length.

The full matched inventory-program comparison included 96 test cases and 48 development cases. On the test cases the checklist alone supported 74/96, selecting the inventory before inference supported 73/96, and adding deterministic decision composition supported 83/96. The median prompt reduction for the last comparison was 1,586 tokens. The same composed variant fell from the checklist's 42/48 to 36/48 on development. The gain differed across splits. The reason for the difference remains open.

### Position of the governing record

In the 112-distractor quantized sweep, stock Qwen4 supported 12/12 cases with the governing record early, 8/12 with it in the middle, and 4/12 with it late. The paired packets contained the same lines, requirements, prior answers, and evidence IDs. Moving the record changed the result even though no evidence was added or removed. Many late failures reused a prior state or assigned a known status when the governing record gave two possibilities. Each position has four independent histories and three outcomes per history. The result identifies a failure under this particular packet layout and runtime.

## Run completion

The study window closed at 6:10 PM Pacific on December 13, 2026. The stable local sweep saved 1,078 predictions and reached its deadline during phase seven. One request timed out at the cutoff. The dedicated inference server was released. The experiment report preserves the completed subset for each comparison.
