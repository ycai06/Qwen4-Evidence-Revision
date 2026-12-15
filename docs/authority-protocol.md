# Evidence authority follow-up

The follow-up asks whether Qwen4-35B-A3B can tell which observation governs a capability after an update. A specific failure is changing the unaffected component after a newer record mentions only the other component. A second failure is accepting a newer record from a different environment or from an issuer that lacks authority over the named field.

## Evidence sets

The first cohort comprises 12 deployment histories. Some revisit technologies in the original benchmark with different release rules and histories. The transfer cohort uses eight different ecosystems absent from the original fine-tuning split and the first cohort. Each history is an evaluation unit. Its layouts reuse the same underlying evidence. The release requirements are paraphrases of the linked official documentation. The deployment records, issuer identities, snapshots, prior answers, and cutoffs are written for the study.

The three main layouts move identical update records through forward, reverse, and rotated order. An evidence ID stays stable across its layouts. Each history uses an independently shuffled opaque ID map. The fresh transcript omits the previous answer and merges the user turns. An exploratory neutral layout keeps the dialogue structure and replaces the prior answer with an acknowledgment. Use the neutral comparison to examine whether replaying prior answer content matters independently of turn structure.

The optional placement stress test embeds the original update block at the beginning, middle, or end of 24 or 64 other inventory records. Moving this block preserves every document and the distractor order. Distractors name the same fields with plausible observed versions. They are in another scope, outside the revision cutoff, or issued by an unranked source. This tests placing relevant updates among related records. It leaves the initial records and prior answer fixed in earlier turns.

A six-history replay probe holds effective revision fixed and changes the date the reviewer is allowed to know the evidence. The same packet can legitimately yield a different answer after a retroactive withdrawal is recorded. This probe reuses histories from the earlier cohorts and measures transfer to a second timing axis. The distinction between effective and recorded time comes from temporal database research. [Jensen and Snodgrass, Temporal Data Management](https://www2.cs.arizona.edu/~rts/pubs/ISJune96.pdf)

The frozen fixtures store manual before and after status labels and citation targets. The code checks that typed resolution reproduces these labels. Those typed scores test annotation consistency and executable policy semantics. They receive the trusted values, record envelopes, and capability predicates by construction.

## Comparisons

| Method | Input beyond document text | Model task |
|---|---|---|
| Stock Qwen4 | Human-readable authority envelopes and release requirements | Produce both statuses, the decision, and citations |
| Checklist | Same input and a fixed field-by-field process | Same |
| Scope-diverse LoRA | Same stock prompt and the existing GGUF adapter | Same |
| Open quote extraction | Declared observations plus typed release predicates supplied to code | Extract each declared field value, including values from nonbinding records |
| Gated span extraction | Same typed predicates and trusted record metadata, with code selecting eligible observations | Select a literal span for each surviving field, with an explicit abstention option |
| Gated unique-literal control | Same preselection and typed rules as gated span extraction | No model. Accepts a value only when all literal candidates agree |
| Literal baseline | Same field envelopes and typed predicates | No model. Only unique matching literals are accepted |
| Typed ledger | Trusted field values and typed predicates | No model |
| Checklist with encoded rules | Checklist plus the same machine-readable capability predicates used by code | Produce statuses, the decision, and citations |
| Checklist with reasoning enabled | Checklist with the Qwen chat template's low or high reasoning effort | Same |

In a second diagnostic, literal field aliases can restrict candidates to clauses that name the field. The alias trial was added after observing a wrong-field extraction in the transfer cohort. A literal in a matching clause still requires interpretation, and an alias with no matching clause leaves the field unresolved.

The described-field comparison adds a concise caller-supplied label such as “CMake executable used by the build step” for a field called `compile`. The labels contain no inventory values. It tests whether abstentions arise from matching a field name to the prose used in a document.

A separate source selection probe asks for only the governing IDs for each field. It uses the same evidence envelopes, with a field-specific schema that removes the need to compare versions or generate a deployment verdict. Use it to distinguish source selection errors from downstream calculation errors.

Both model extraction variants rely on a predeclared field list and the scopes, revisions, identities, and withdrawals in each envelope. The gated variant also preselects governing records and enumerates literal value spans. It can identify the governing source without reading all records into the model. It can still associate a real value from a source with the wrong field. The raw span and proof inputs remain available for review. An unresolved observation remains unknown and retains its provenance. Invalid model responses fail the trial. Typed records are supplied by a caller that has already authenticated its evidence and encoded its rules.

In an exploratory replay of the open-quote outputs, normalize a value phrase such as “Kubernetes 1.20.10” to an unambiguous literal only if the phrase is an exact match inside the quoted record. A second replay only requires quotes for the governing observations. These controls reuse the original output. They measure how much the strict parser or the requirement to also extract nonbinding fields affected the open-quote baseline.

The first run uses one quantized base checkpoint on the workstation. All direct routines request constrained JSON at temperature zero with seed 42, with prompt caching disabled. The existing LoRA is applied per request. The main analysis uses thinking off. The low and high effort comparisons are exploratory. A high-effort variant also caps reasoning at 512 tokens within a 768-token output budget, leaving space for the JSON answer. [llama.cpp per-request reasoning budget](https://github.com/ggml-org/llama.cpp/discussions/21445) The model has an official high-effort default. The main off setting is a scoped decoding condition. [Qwen4 model card](https://huggingface.co/Qwen/Qwen4-35B-A3B#thinking-control) It consumes a separate token budget and can run out of room for the response. Source archives preserve each final response, usage, termination reason, and the fixture checksum. The data do not contain private deployment records.

## Outcomes and comparisons

The main metric requires the exact two statuses, exact deployment decision, and exact set of cited IDs for each capability. A second metric requires both statuses, so a disagreement about which records to cite cannot be confused with a reasoning failure. Citation array order is ignored. An abstention can be correct if the reference says the evidence is unresolved. A malformed output or a conservative deferral on a known case scores zero. The analysis also counts false approvals and reports token and time medians for measured calls.

A separate proof replay accepts the answer when a strict subset of the expected citations settles a yes or no status under its encoded rule. It requires the rule IDs and rejects unrelated citations. A field contributes a value only when its full governing citation set is present. An unknown status still requires the complete reference set.

For paired comparisons the analysis averages matched layout results within each history and bootstraps histories. Gains and losses count the original matched trials. Report the two cohorts separately. The suite is hand-authored and small, so the intervals describe sensitivity to these sampled histories. The evidence does not estimate deployment-population error rates. The fresh, neutral, dual-cutoff, long-context, and reasoning-effort analyses are exploratory. Repeat the comparisons from the JSONL archives with `authority_report.py`. Paired timing uses each request's server prompt evaluation and generation time.


## Review packet contract

A packet supplies `initial` and `update` text with each record on its own line. Prefix each line with a unique ID in square brackets. Put the following in `authority_policy`.

- `rules` defines separate `primary` and `secondary` conditions and gives each rule's supporting record IDs. Conditions support `all`, `any`, `not`, `equals`, `at_least`, and `before`.
- `authority.scope` identifies the deployment. An attestation's scope must match it exactly. `as_of` bounds the effective revision. Optional `known_by` bounds when the attestation was recorded and requires an `observed_revision` on every record.
- `authority.ranks` maps each field to its issuer ranks. For each field, compare issuer rank first and effective revision second. Observations at the same precedence are all retained. The rules are evaluated across possible values unless the known conditions already settle the outcome.
- Each `authority.records` entry names its `id`, `issuer`, `scope`, and `revision`. In offline mode it supplies its own `facts`. In extraction mode set `extract_authority_values` in the packet and name the record's `fields` instead. The extractor can select dotted version strings, integers, explicit booleans, and quoted string values. Bare `on` and `off` are also supported. The optional `field_descriptions` map under `authority_policy` gives human-readable labels. The separate optional `field_aliases` map lists literal spellings that must appear in the same clause as a candidate.
- A `withdraws` object maps a field to the IDs of earlier observations by the same issuer in the same scope. A withdrawn observation stays ineligible. A newer attestation can supply a value. The withdrawal preserves the other fields from the earlier record.

Typed inputs are the caller's attestation. Authenticate issuers before encoding their attestations. An extracted span is a verifiable substring, and a reviewer can inspect it if the surrounding sentence calls its interpretation into question.

## Prior research

- LEDGER applies a fixed trust order to model-extracted slots and retains their history. It identifies the same grounding limitation found in our Compose error. A literal can appear in a document while describing another service. It assumes an observation is effective when stated. This study gives each field a caller-declared scope and rank, preserves tied observations, and tests late-recorded corrections separately from effective revision. [LEDGER preprint](https://arxiv.org/html/2611.20927v1)
- Bitemporal conversational memory tracks when a fact was valid and when the database learned it. The replay probe here applies those established axes to a controlled deployment verdict with scoped withdrawals. [Niksarli and Baheti preprint](https://arxiv.org/abs/2607.26520)
- TRACK tests whether a knowledge update propagates through multi-hop dependent reasoning. This follow-up supplies the authority policy and measures whether a local model selects the governing observations before applying one or two capability rules. [TRACK](https://aclanthology.org/2026.eacl-long.273/)
- LawInForce-eCFR already measures scope, temporal validity, and supporting text together in a versioned corpus, with controlled amendment cases and an authority-first retriever. This is the closest evaluation overlap. The present contribution is an engineering benchmark and intervention for deployment attestations on one open checkpoint. [LawInForce-eCFR](https://aclanthology.org/2026.aacl-long.42/)
- ECON and ConflictScore examine conflicting evidence in responses and grounding documents. The present histories contain a specified decision policy, so the responder can be tested on whether it uses superseding observations or preserves genuine ambiguity. [ECON](https://aclanthology.org/2024.emnlp-main.447/) · [ConflictScore](https://arxiv.org/abs/2606.26437)
- Conversational inertia research studies how models imitate their prior answers in multi-turn settings. The neutral-history control in this follow-up is limited to prior answer content. [Mitigating Conversational Inertia in Multi-Turn Agents](https://proceedings.mlr.press/v306/wan26a.html)
- The joint status and citation metric adapts the distinction between correctness and source grounding. The placement stress test uses the controlled document movement studied in long-context retrieval. [ALCE](https://aclanthology.org/2023.emnlp-main.398/) · [Lost in the Middle](https://arxiv.org/abs/2307.03172)


## Reproducing the follow-up

Run unit tests and recalculate the archived results without a model server.

```sh
python3 -m unittest discover -s tests
python3 authority_reference.py --iterations 50000
python3 authority_report.py runs/followup/audit.jsonl
python3 authority_report.py runs/followup/audit.jsonl --exclude-case kotlin-artifacts
python3 authority_report.py runs/followup/kotlin-correction.jsonl --fixtures data/authority-kotlin-correction.json
python3 authority_report.py runs/followup/transfer.jsonl --fixtures data/authority-transfer.json
python3 authority_report.py runs/followup/replay.jsonl --fixtures data/authority-replay.json --layouts incident hindsight
python3 authority_errors.py --examples 2
python3 authority_quote_replay.py runs/followup/audit.jsonl
python3 authority_report.py runs/followup/stress-transfer.jsonl --fixtures data/authority-transfer.json --additional-archive runs/followup/stress-reasoning.jsonl --layouts late-64
python3 authority_proof_replay.py runs/followup/transfer.jsonl --fixtures data/authority-transfer.json
```

The optional placement-input check uses the running server's tokenizer and replays the gated extractor without inference.

```sh
python3 authority_stress.py runs/placement-inputs.json --fixtures data/authority-audit.json data/authority-transfer.json
```

For fresh model outputs, start the local server with `serve-local.sh`. The scope-diverse LoRA method expects its converted GGUF in `runs/`. All other methods can run with the compatible base checkpoint alone. The following small run tests one case with no adapter.

```sh
python3 authority_audit.py runs/sample-authority.jsonl --case rust-tools \
  --layouts forward reverse --include base gated typed
python3 authority_report.py runs/sample-authority.jsonl --layouts forward reverse
```
