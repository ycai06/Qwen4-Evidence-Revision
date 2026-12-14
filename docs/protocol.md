# Evidence revision study protocol

## Questions

1. When the governing inventory changes, does Qwen4 update the relevant capability while preserving the unaffected capability?
2. Does evidence-targeted LoRA improve supported judgments beyond a source-checking prompt and an answer-format control?
3. How much of the remaining problem can be handled by deterministic inventory precedence and decision rules?
4. Do any gains survive a new response schema, longer packets, or hand-written exceptions?

## Core comparison

The training split covers Python, PostgreSQL, and Git. Evaluation uses SQLite for development, Go and Rust for the primary unseen-family test, and eight hand-written cases on Node.js, TypeScript, Django, and NumPy. The BF16 conditions share identical greedy prompts within each arm, the same upstream checkpoint, and the same 108 benchmark cases. The unseen-family test has 72 cases in 24 layout-specific parent groups before accounting for possible parent reuse between layouts. Prompt-only baseline comparisons and the format-only adapter use this same held-out dataset. The pretrained model may already know facts used in the cards. The counterfactual vendor-fork comparison deliberately changes a threshold while retaining the old assessment and the follow-up.

The original comparison uses one training seed, one epoch, and one LoRA rank. Report differences as a pilot and show the outcome families, exact denominators, and paired uncertainty. A large format gain should prompt the question of whether more component judgments, evidence IDs, or both became correct. Treat the alternate response contract as a separate test of schema following.

## Program comparisons

A simple resolver can use generation numbers and source authority for structured inventory. It is intentionally limited to an explicit input contract. The model-selection alternative asks for source IDs before deciding. The grammar-only condition provides the same shape constraint without selecting records. On the generated ledger, the deterministic evaluator can also solve the explicit threshold and decision rules directly. This establishes what the designed input format makes mechanically decidable. It does not demonstrate how well free-form historical documents can be reduced to that representation.

The two-stage route program asks the language model only for capability statuses and applies the planner's documented choice rule in code. This addresses errors where statuses and the final decision contradict each other. Record both correct underlying statuses and correct recommendations.

## Interpretation

A supported decision requires the correct component outcomes and inventory and release citations. Separate recoverable fenced JSON, strict exact answer, and supported decision. Within-family scenario parents are the unit for paired bootstrap uncertainty. The design measures revision under simulated deployment histories. It does not cover dynamic software installation, source verification beyond the named records, or arbitrary operational decisions.

Program variants were iterated using preliminary observations, including errors in the running test suite. Those comparisons are exploratory. A confirmatory follow-up would freeze the program and use an independently written packet set without the same record layout or evidence wording.

## Scope-diverse follow-up

The first adapter's training conversations always update primary and explicitly preserve secondary. Its hand-written audit errors include stale citation IDs for revised components. A follow-up keeps the same base model, LoRA parameter count, output contract, sample count, and training recipe. Half of its examples come from the first recipe. The other half allow updates to one component, both components, or neither. The added conversations mix affirmative, unchanged, and uncertain reports across Python, PostgreSQL, and Git. A separate 48-case scope test uses Go and Rust. Compare both adapters using that same test. The new examples introduce more than one input difference, including new evidence wording as well as update scope. The hand-written audit already informed the intervention, so its follow-up score is exploratory.

## Successive revisions and local deployment

The trajectory probe carries the governing source IDs forward over four changes that alternate components. One arm supplies the correct prior answer, and another uses the model's previous actual output. This distinguishes a single-turn revision under correct context from one that inherits prior model mistakes. The base and adapter conditions run with the same quantized GGUF model and request-specific adapter scales.

## Conditional evidence audit

A separate eight-case audit requires reasoning about Node.js module graphs, NumPy binary compatibility, Go module directives, Rust editions, SQLite data formats, CPython build/runtime differences, Django patch support, and TypeScript aliases. These cases were authored after the first audit exposed stale citations. Compare quantized stock, the checklist, and both revision adapters under one grammar. The scorer checks each capability, the decision, and coverage of the decisive documents and inventory IDs. It accepts the specified interchangeable source where the official releases describe the same condition. This is a new small exploratory audit.

The repeated-revision pilot includes matched conflicting inventory packets with increased distractor counts. The tested maximum final-turn prompt was 14,451 tokens for the longer teacher-forced histories, below the local server's 20,480-token context setting. Both packet lengths keep the original gold outcomes and authority order.

The local timing probe compares a checklist with a resolver that keeps the governing inventory and composes the final decision. Timing uses llama-server's measured prefill plus generation durations with prompt caching disabled. This excludes waiting in the local request queue. The paired cases come from outside the earlier program comparison's parent sample.
