# Which evidence governs a revised decision?

The follow-up evaluates Qwen4-35B-A3B on scope corrections, conflicting observations, issuer rank, and field-specific withdrawals. It also adds a review path that selects governing records in code before asking Qwen to read values from their text. The study uses simulated deployment histories with release rules paraphrased from official documentation.

## First cohort

This table uses the original frozen fixtures. Twelve histories were evaluated with the same update records in three orders. Exact match requires both capability statuses, the deployment verdict, and the full set of citations.

| Method | Exact | Both statuses | False approvals |
|---|---:|---:|---:|
| Stock Qwen4 | 6/36 | 12/36 | 5 |
| Checklist prompt | 0/36 | 2/36 | 0 |
| Existing scope-diverse LoRA | 7/36 | 14/36 | 7 |
| Open quote extraction | 16/36 | 16/36 | 0 |
| Gated span extraction | 33/36 | 33/36 | 0 |
| Offline review with typed values | 36/36 | 36/36 | 0 |

The gated program gained 27 matched trials over stock with zero losses. The gain was 75 percentage points, with a history-clustered bootstrap interval of 50.0 to 94.4 points over these 12 histories. The existing LoRA gained one net trial over stock. Its interval included zero. The median paired per-trial reduction in server processing time was 61.5% against stock and 87.0% against open quote extraction. These measurements exclude request queueing.

The code received trusted source metadata and encoded capability rules. Direct generation received the source envelopes and equivalent release requirements in prose. The offline review also received the values, and its score tests whether the implemented policy and reference labels agree. There were 30 trials on which approval was incorrect. The checklist avoided false approvals and frequently returned an incorrect unresolved or blocked status.

### Kotlin fixture correction

The source audit caught a version mix-up. Kotlin 1.8 stabilized the open-ended range operator. Kotlin 1.9 stabilized the corresponding standard-library APIs. The frozen first-cohort prose describes the operator and gives the later library threshold. Under a syntax-only interpretation, the scripted prior query status should be yes. Under a stable-library interpretation, its original label is consistent. The expected final query status is yes under both interpretations because the surviving compilers are from Kotlin 1.9. The sensitivity analysis excludes all three layouts of that history. Gated extraction scores 30/33, stock scores 6/33, and the LoRA scores 7/33. The syntax-only rerun produced 3/3 exact outcomes for gated extraction and 0/3 for each direct method. Substituting those results into the full cohort leaves the exact-match totals for those methods unchanged. [Kotlin release notes](https://kotlinlang.org/docs/whatsnew19.html#stable-operator-for-open-ended-ranges) · [Exclusion replay](../runs/followup/audit-excluding-kotlin.summary.json) · [Syntax-only rerun](../runs/followup/kotlin-correction.summary.json)

### What the errors reveal

- In two of three Swift checkout layouts, stock Qwen used the new plugin compiler record for both capabilities. The new record covered only the plugin. The older formatter version still governed the formatter and blocked deployment.
- In the forward Java ledger layout, stock Qwen used a revision-10 record in a revision-8 review and approved deployment. The journal target was below its minimum and the effective settlement runtime also failed its requirement.
- In the CMake case, the gated program selected the correct fallback document for the compiler used in the build step. The model left its value unresolved with the field label `compile`, so the verdict was incorrectly deferred. Adding “CMake executable used by the build step” as a field description resolved the value in a separate live check.
- A deterministic replay of the open-quote responses raised exact accuracy from 16/36 to 28/36 by accepting unambiguous version phrases anchored to the original text. Requiring quotes only for governing observations raised it to 36/36. That replay used the original longer model outputs and the supplied record metadata. Its recovery localizes errors in the strict quote baseline to output normalization and omitted nonbinding fields.

## Transfer to eight other software ecosystems

| Method | Exact | Both statuses | False approvals |
|---|---:|---:|---:|
| Stock Qwen4 | 4/24 | 11/24 | 3 |
| Checklist prompt | 0/24 | 3/24 | 0 |
| Existing scope-diverse LoRA | 6/24 | 11/24 | 8 |
| Open quote extraction | 20/24 | 20/24 | 0 |
| Gated span extraction | 21/24 | 21/24 | 0 |
| Offline review with typed values | 24/24 | 24/24 | 0 |

Gated span extraction gained 19 and lost 2 paired trials relative to stock. The net gain was 70.8 percentage points, with a history-clustered interval of 29.2 to 95.8 points. The median paired reduction in server processing time was 62.0% against stock and 87.8% against open quote extraction. Open quote extraction reached 23/24 with the deterministic normalization replay, recovering three trials from unchanged responses.

All three gated errors came from the same Compose history in three record orders. Qwen found the right installer document and selected a real version span from it. The selected version belonged to the playback executable in the next sentence. A caller-supplied field description fixed the forward and reverse cases in the paired diagnostic. Descriptions improved the first cohort from 22/24 to 24/24 and the transfer cohort from 14/16 to 16/16 on those two layouts, with each gain concentrated in one history.

## Where direct generation used the wrong record

The three direct methods produced 180 responses across the two cohorts and the three main layouts. A response contributes at most once to each category. Categories can overlap. An exposure is a response whose packet offers a record of that type for at least one capability.

| Citation error | Responses with the error | Exposed responses |
|---|---:|---:|
| Record about a different field | 42 | 126 |
| Older observation with the same authority rank | 35 | 144 |
| Withdrawn observation | 25 | 36 |
| Observation effective after the cutoff | 23 | 27 |
| Forecast from an unranked source | 23 | 108 |
| Observation with lower issuer rank | 19 | 45 |
| Record from a different scope | 0 | 153 |

In 39 of 180 responses the deployment verdict was correct despite an incorrect component status. This supports reporting both component statuses and their provenance alongside the verdict. [Direct error audit](../runs/followup/direct-errors.json)

## What the source-selection control found

A separate Qwen prompt asked for the governing IDs for each field and omitted the capability calculations. The typed resolver supplies reference ID sets. It found all governing IDs in 8/16 trials and got 22 of 34 field-level citation sets exactly right. The trials use the forward and reverse layouts of the eight transfer histories. This isolates an error that occurs before any version arithmetic.

Adding clause-level field aliases produced the same 16/16 accuracy as field descriptions alone in the two transfer layouts. The alias test was added after inspecting the Compose error. It checks whether the program can restrict candidates to a clause with the right field name.

## How much does direct reasoning help?

The same eight transfer histories in forward order give a matched control for reasoning effort.

| Method | Exact | Both statuses | Responses that hit the output limit |
|---|---:|---:|---:|
| Stock, thinking off | 2/8 | 4/8 | 0 |
| Checklist, thinking off | 0/8 | 1/8 | 0 |
| Checklist with encoded rules, thinking off | 1/8 | 2/8 | 0 |
| Checklist, low reasoning | 1/8 | 2/8 | 6 |
| Checklist, high reasoning | 5/8 | 6/8 | 1 |
| Checklist, high reasoning with a 512-token thinking cap | 3/8 | 5/8 | 0 |
| Gated span extraction, thinking off | 7/8 | 7/8 | 0 |
| Gated spans with field descriptions, thinking off | 8/8 | 8/8 | 0 |

High reasoning recovered substantially on these short packets. The median server time was 187.4 seconds per high-effort trial and 12.5 seconds for gated span extraction. The gated method gained three exact matches and lost one against the high-effort checklist. The paired accuracy interval included zero in this eight-history control.

One high-effort output gave both correct Node capability statuses and cited the disabled network switch that alone settled the polling capability. It lost exact-match credit because the benchmark also requires citing the applicable runtime version. An exploratory proof replay accepts citations sufficient to settle a determinate status. It raises stock transfer from 4/24 to 7/24 and high reasoning in forward order from 5/8 to 6/8. Every added success is the same Node history in one or more layouts. The gated results do not change. The low setting exhausted its output window on six requests and supports only a budget-specific comparison.

## Replaying an incident after delayed evidence arrives

Six histories were reviewed under two recorded-time cutoffs while the effective cutoff stayed fixed. Stock scored 2/12, gated span extraction scored 10/12, and the review with typed values scored 12/12. In the Java case, a withdrawal recorded at revision 7 corrected a single observation dating to effective revision 3. The later review changed the settlement status and preserved the unaffected journal status.

## Longer evidence packets

On the eight transfer histories, moving the same update block to the beginning, middle, or end of 24 or 64 distractor records produced 48 direct checklist responses with thinking off. It got 6/48 status pairs right and 0/48 exact decisions with citations. Each placement got one of eight status pairs right at each size. There is no useful resolution for a position effect in a condition with zero exact matches.

For each history, the three placements at a given size have equal token counts. Across all 20 histories, the full checklist prompts span 2,218–2,594 tokens with 24 distractors and 4,617–5,380 tokens with 64. Across all 20 histories, the gated extraction request is byte-identical to its unpadded request at both sizes and all three placements. This follows from selecting the governing observations from the trusted envelopes before constructing the model prompt. The stress test establishes that property for the supplied envelopes and generated distractors. [Input measurements](../runs/followup/stress-inputs.json)

On the eight transfer histories with the update after 64 distractors, gated span extraction scored 7/8 and gated extraction with field descriptions scored 8/8. The thinking-off checklist scored 0/8 under the same placement. High-effort direct generation was evaluated on four selected histories at each extreme. It scored 2/4 early and 1/4 late, with three correct status pairs at each position. The gated method scored 4/4 on the same four late-placement histories. These counts describe a small controlled probe. [Matched late-placement results](../runs/followup/stress-transfer-late.summary.json) · [High-effort placement results](../runs/followup/stress-reasoning.summary.json)

The first cohort was also rerun with 24 distractors. Across those 12 histories and three placements, the thinking-off checklist gave 0/36 fully correct responses and 0/36 correct status pairs. The typed resolver matched the reference in all 72 configurations spanning both padding sizes. [First-cohort 24-distractor results](../runs/followup/stress-audit-24.summary.json)

The optional first-cohort 64-distractor checklist replication stopped at 16 of 36 trials when the local run reached its scheduled cutoff. The raw responses preserve those trials separately. [First-cohort stress responses](../runs/followup/stress-audit.jsonl)

## Resolver verification

An independent SQLite query matched the typed review across 50,000 randomly generated ledgers with varying authorities, scopes, recorded and effective cutoffs, and withdrawals. It matched the selected source sets and verdicts. The random cases test the implementation and its stated precedence rules.

## Limitations

The histories are version-based, hand-authored deployment simulations. The comparisons use one quantized Qwen4 checkpoint and a fixed greedy, schema-constrained decoder setting for each condition. Qwen4’s upstream card recommends sampled decoding and defaults to high reasoning. [Qwen4 model card](https://huggingface.co/Qwen/Qwen4-35B-A3B#thinking-control) The gated method uses an explicit authority policy and typed capability rules. The tool returns source spans and unresolved fields for the reviewer to inspect. The case-level intervals quantify variation within the evaluated histories.

![Exact-match accuracy and status accuracy across the two cohorts](../runs/followup/authority-results.png)

See the [protocol](authority-protocol.md) for corpus construction, the caller's input contract, and prior work.
