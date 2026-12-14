# Qwen4 evidence revision results

Generated 2026-12-14T02:10:15+00:00. Running comparisons use the results collected so far.

## BF16 base and LoRA

| Split | Model/prompt | Cases | JSON | Primary | Decision | Supported | Strict exact |
|---|---|---:|---:|---:|---:|---:|---:|
| audit | audit-base-checklist | 8 | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | 6/8 (75.0%) | 6/8 (75.0%) |
| audit | audit-base-stock | 8 | 3/8 (37.5%) | 3/8 (37.5%) | 3/8 (37.5%) | 3/8 (37.5%) | 3/8 (37.5%) |
| audit | audit-tuned-checklist | 8 | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | 5/8 (62.5%) | 5/8 (62.5%) |
| audit | audit-tuned-stock | 8 | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | 6/8 (75.0%) | 6/8 (75.0%) |
| dev | base-checklist | 36 | 29/36 (80.6%) | 26/36 (72.2%) | 27/36 (75.0%) | 23/36 (63.9%) | 23/36 (63.9%) |
| test | base-checklist | 72 | 59/72 (81.9%) | 53/72 (73.6%) | 51/72 (70.8%) | 48/72 (66.7%) | 47/72 (65.3%) |
| dev | base-stock | 36 | 31/36 (86.1%) | 27/36 (75.0%) | 28/36 (77.8%) | 16/36 (44.4%) | 16/36 (44.4%) |
| test | base-stock | 72 | 59/72 (81.9%) | 54/72 (75.0%) | 54/72 (75.0%) | 43/72 (59.7%) | 43/72 (59.7%) |
| dev | tuned-checklist | 36 | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) |
| test | tuned-checklist | 72 | 72/72 (100.0%) | 72/72 (100.0%) | 72/72 (100.0%) | 72/72 (100.0%) | 72/72 (100.0%) |
| dev | tuned-stock | 36 | 36/36 (100.0%) | 35/36 (97.2%) | 36/36 (100.0%) | 35/36 (97.2%) | 35/36 (97.2%) |
| test | tuned-stock | 72 | 72/72 (100.0%) | 72/72 (100.0%) | 72/72 (100.0%) | 72/72 (100.0%) | 72/72 (100.0%) |
| audit | audit-format-only-checklist | 8 | 7/8 (87.5%) | 7/8 (87.5%) | 7/8 (87.5%) | 6/8 (75.0%) | 6/8 (75.0%) |
| audit | audit-format-only-stock | 8 | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | 6/8 (75.0%) | 6/8 (75.0%) |
| dev | format-only-checklist | 36 | 34/36 (94.4%) | 26/36 (72.2%) | 30/36 (83.3%) | 24/36 (66.7%) | 24/36 (66.7%) |
| test | format-only-checklist | 72 | 71/72 (98.6%) | 57/72 (79.2%) | 62/72 (86.1%) | 50/72 (69.4%) | 50/72 (69.4%) |
| dev | format-only-stock | 36 | 32/36 (88.9%) | 23/36 (63.9%) | 29/36 (80.6%) | 14/36 (38.9%) | 14/36 (38.9%) |
| test | format-only-stock | 72 | 70/72 (97.2%) | 50/72 (69.4%) | 60/72 (83.3%) | 36/72 (50.0%) | 36/72 (50.0%) |
| audit | audit-scope-diverse-checklist | 8 | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | 5/8 (62.5%) | 5/8 (62.5%) |
| audit | audit-scope-diverse-stock | 8 | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | 6/8 (75.0%) | 6/8 (75.0%) |
| dev | scope-diverse-checklist | 36 | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) |
| test | scope-diverse-checklist | 72 | 72/72 (100.0%) | 70/72 (97.2%) | 71/72 (98.6%) | 70/72 (97.2%) | 70/72 (97.2%) |
| dev | scope-diverse-stock | 36 | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) |
| test | scope-diverse-stock | 72 | 72/72 (100.0%) | 72/72 (100.0%) | 72/72 (100.0%) | 72/72 (100.0%) | 72/72 (100.0%) |

**Matched changes in supported decisions**

| Split | Comparison | Matched cases | Difference | Paired 95% interval |
|---|---|---:|---:|---:|
| audit | base-checklist vs base-stock | 8 | +37.5 pp | -12.5 to +87.5 pp |
| audit | tuned-stock vs base-stock | 8 | +37.5 pp | +0.0 to +75.0 pp |
| audit | tuned-stock vs base-checklist | 8 | +0.0 pp | -37.5 to +37.5 pp |
| audit | tuned-checklist vs base-checklist | 8 | -12.5 pp | -37.5 to +0.0 pp |
| audit | format-only-stock vs base-stock | 8 | +37.5 pp | +0.0 to +75.0 pp |
| audit | tuned-stock vs format-only-stock | 8 | +0.0 pp | +0.0 to +0.0 pp |
| dev | base-checklist vs base-stock | 36 | +19.4 pp | +0.0 to +41.7 pp |
| dev | tuned-stock vs base-stock | 36 | +52.8 pp | +36.1 to +72.2 pp |
| dev | tuned-stock vs base-checklist | 36 | +33.3 pp | +13.9 to +55.6 pp |
| dev | tuned-checklist vs base-checklist | 36 | +36.1 pp | +16.7 to +58.3 pp |
| dev | format-only-stock vs base-stock | 36 | -5.6 pp | -16.7 to +5.6 pp |
| dev | tuned-stock vs format-only-stock | 36 | +58.3 pp | +44.4 to +72.2 pp |
| test | base-checklist vs base-stock | 72 | +6.9 pp | -3.0 to +17.5 pp |
| test | tuned-stock vs base-stock | 72 | +40.3 pp | +29.0 to +52.6 pp |
| test | tuned-stock vs base-checklist | 72 | +33.3 pp | +22.7 to +44.9 pp |
| test | tuned-checklist vs base-checklist | 72 | +33.3 pp | +22.7 to +44.9 pp |
| test | format-only-stock vs base-stock | 72 | -9.7 pp | -16.7 to +0.0 pp |
| test | tuned-stock vs format-only-stock | 72 | +50.0 pp | +42.9 to +57.1 pp |

## Local quantized model

Local sweep status **deadline**, phase 7, 1078 recorded results. Deadline 2026-12-14T02:10:00+00:00. A separate exploratory run contains 209 predictions from before and around the restart.

| Split | Layout | Distractors | Prompt | Effort | Cases | Supported | Strict exact |
|---|---|---:|---|---|---:|---:|---:|
| dev | early | 112 | checklist | off | 6 | 4/6 (66.7%) | 4/6 (66.7%) |
| dev | early | 112 | stock | off | 6 | 6/6 (100.0%) | 6/6 (100.0%) |
| dev | late | 112 | checklist | off | 6 | 3/6 (50.0%) | 3/6 (50.0%) |
| dev | late | 112 | stock | off | 6 | 4/6 (66.7%) | 4/6 (66.7%) |
| dev | middle | 0 | checklist | off | 12 | 7/12 (58.3%) | 7/12 (58.3%) |
| dev | middle | 0 | fresh | off | 12 | 6/12 (50.0%) | 6/12 (50.0%) |
| dev | middle | 0 | stock | off | 12 | 7/12 (58.3%) | 7/12 (58.3%) |
| dev | middle | 24 | checklist | off | 6 | 6/6 (100.0%) | 6/6 (100.0%) |
| dev | middle | 24 | stock | off | 6 | 5/6 (83.3%) | 5/6 (83.3%) |
| dev | middle | 112 | checklist | off | 6 | 4/6 (66.7%) | 4/6 (66.7%) |
| dev | middle | 112 | stock | off | 6 | 6/6 (100.0%) | 6/6 (100.0%) |
| dev | short | 0 | checklist | low | 44 | 3/44 (6.8%) | 3/44 (6.8%) |
| dev | short | 0 | checklist | off | 48 | 37/48 (77.1%) | 37/48 (77.1%) |
| dev | short | 0 | fresh | low | 45 | 1/45 (2.2%) | 1/45 (2.2%) |
| dev | short | 0 | fresh | off | 45 | 8/45 (17.8%) | 8/45 (17.8%) |
| dev | short | 0 | stock | low | 44 | 2/44 (4.5%) | 2/44 (4.5%) |
| dev | short | 0 | stock | off | 48 | 20/48 (41.7%) | 19/48 (39.6%) |
| test | early | 112 | checklist | off | 12 | 8/12 (66.7%) | 8/12 (66.7%) |
| test | early | 112 | stock | off | 12 | 12/12 (100.0%) | 12/12 (100.0%) |
| test | late | 112 | checklist | off | 12 | 4/12 (33.3%) | 4/12 (33.3%) |
| test | late | 112 | stock | off | 12 | 4/12 (33.3%) | 4/12 (33.3%) |
| test | middle | 0 | checklist | off | 24 | 17/24 (70.8%) | 17/24 (70.8%) |
| test | middle | 0 | fresh | off | 24 | 8/24 (33.3%) | 8/24 (33.3%) |
| test | middle | 0 | stock | off | 24 | 15/24 (62.5%) | 15/24 (62.5%) |
| test | middle | 24 | checklist | off | 12 | 5/12 (41.7%) | 5/12 (41.7%) |
| test | middle | 24 | stock | off | 12 | 6/12 (50.0%) | 6/12 (50.0%) |
| test | middle | 112 | checklist | off | 12 | 6/12 (50.0%) | 6/12 (50.0%) |
| test | middle | 112 | stock | off | 12 | 8/12 (66.7%) | 8/12 (66.7%) |
| test | short | 0 | checklist | low | 90 | 8/90 (8.9%) | 8/90 (8.9%) |
| test | short | 0 | checklist | off | 96 | 72/96 (75.0%) | 72/96 (75.0%) |
| test | short | 0 | fresh | low | 90 | 3/90 (3.3%) | 3/90 (3.3%) |
| test | short | 0 | fresh | off | 90 | 21/90 (23.3%) | 19/90 (21.1%) |
| test | short | 0 | stock | low | 90 | 10/90 (11.1%) | 10/90 (11.1%) |
| test | short | 0 | stock | off | 96 | 54/96 (56.2%) | 53/96 (55.2%) |

## Evidence selection program

Each row compares a program variant with the strongest grammar-only baseline on their shared cases.

| Split | Mode | Paired cases | Baseline supported | Variant supported | Baseline exact | Variant exact | Median input token change |
|---|---|---:|---:|---:|---:|---:|---:|
| dev | shortlist-constrained | 48 | 42/48 (87.5%) | 40/48 (83.3%) | 42/48 (87.5%) | 40/48 (83.3%) | +290 |
| dev | resolved-inventory | 48 | 42/48 (87.5%) | 34/48 (70.8%) | 42/48 (87.5%) | 34/48 (70.8%) | -1591 |
| dev | resolved-composed | 48 | 42/48 (87.5%) | 36/48 (75.0%) | 42/48 (87.5%) | 36/48 (75.0%) | -1591 |
| test | shortlist-constrained | 96 | 74/96 (77.1%) | 57/96 (59.4%) | 74/96 (77.1%) | 57/96 (59.4%) | +284 |
| test | resolved-inventory | 96 | 74/96 (77.1%) | 73/96 (76.0%) | 74/96 (77.1%) | 73/96 (76.0%) | -1586 |
| test | resolved-composed | 96 | 74/96 (77.1%) | 83/96 (86.5%) | 74/96 (77.1%) | 83/96 (86.5%) | -1586 |
| audit | shortlist-constrained | 8 | 6/8 (75.0%) | 2/8 (25.0%) | 6/8 (75.0%) | 2/8 (25.0%) | +240 |
| audit | resolved-inventory | 8 | 6/8 (75.0%) | 5/8 (62.5%) | 6/8 (75.0%) | 5/8 (62.5%) | -69 |

## Updates to either component or both

| Condition | Updated components | Cases | Primary | Secondary | Supported |
|---|---|---:|---:|---:|---:|
| scope-base-checklist | all | 48 | 14/48 (29.2%) | 14/48 (29.2%) | 14/48 (29.2%) |
| scope-base-checklist | primary | 12 | 1/12 (8.3%) | 1/12 (8.3%) | 1/12 (8.3%) |
| scope-base-checklist | secondary | 12 | 5/12 (41.7%) | 5/12 (41.7%) | 5/12 (41.7%) |
| scope-base-checklist | both | 12 | 0/12 (0.0%) | 0/12 (0.0%) | 0/12 (0.0%) |
| scope-base-checklist | advisory | 12 | 8/12 (66.7%) | 8/12 (66.7%) | 8/12 (66.7%) |
| scope-tuned-checklist | all | 48 | 48/48 (100.0%) | 48/48 (100.0%) | 48/48 (100.0%) |
| scope-tuned-checklist | primary | 12 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |
| scope-tuned-checklist | secondary | 12 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |
| scope-tuned-checklist | both | 12 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |
| scope-tuned-checklist | advisory | 12 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |
| scope-tuned-stock | all | 48 | 48/48 (100.0%) | 48/48 (100.0%) | 48/48 (100.0%) |
| scope-tuned-stock | primary | 12 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |
| scope-tuned-stock | secondary | 12 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |
| scope-tuned-stock | both | 12 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |
| scope-tuned-stock | advisory | 12 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |
| scope-v1-stock | all | 48 | 45/48 (93.8%) | 41/48 (85.4%) | 36/48 (75.0%) |
| scope-v1-stock | primary | 12 | 11/12 (91.7%) | 12/12 (100.0%) | 10/12 (83.3%) |
| scope-v1-stock | secondary | 12 | 12/12 (100.0%) | 9/12 (75.0%) | 9/12 (75.0%) |
| scope-v1-stock | both | 12 | 10/12 (83.3%) | 8/12 (66.7%) | 5/12 (41.7%) |
| scope-v1-stock | advisory | 12 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |

Paired difference for scope-diverse LoRA vs v1 on 48 cases: +25.0 pp (95% interval +13.0 to +38.6 pp).

## Output contract transfer

| Model | Split | Cases | New contract | Old contract emitted | Supported |
|---|---|---:|---:|---:|---:|
| transfer-base | audit | 8 | 8/8 (100.0%) | 0/8 (0.0%) | 7/8 (87.5%) |
| transfer-base | test | 36 | 21/36 (58.3%) | 0/36 (0.0%) | 13/36 (36.1%) |
| transfer-format-only | audit | 8 | 8/8 (100.0%) | 0/8 (0.0%) | 6/8 (75.0%) |
| transfer-format-only | test | 36 | 34/36 (94.4%) | 0/36 (0.0%) | 19/36 (52.8%) |
| transfer-scope-diverse | audit | 8 | 8/8 (100.0%) | 0/8 (0.0%) | 5/8 (62.5%) |
| transfer-scope-diverse | test | 36 | 36/36 (100.0%) | 0/36 (0.0%) | 34/36 (94.4%) |
| transfer-tuned | audit | 8 | 8/8 (100.0%) | 0/8 (0.0%) | 7/8 (87.5%) |
| transfer-tuned | test | 36 | 36/36 (100.0%) | 0/36 (0.0%) | 36/36 (100.0%) |

## Additional challenges

### Migration routes

| Approach | Cases | Correct route | All capability statuses correct |
|---|---:|---:|---:|
| direct | 12 | 8/12 (66.7%) | 11/12 (91.7%) |
| program | 12 | 11/12 (91.7%) | 11/12 (91.7%) |

### Counterfactual release thresholds

| Prompt | Evidence change | Cases | Primary status | Supported |
|---|---|---:|---:|---:|
| schema | authentic-threshold | 12 | 12/12 (100.0%) | 12/12 (100.0%) |
| schema | changed-threshold | 12 | 12/12 (100.0%) | 12/12 (100.0%) |
| schema | irrelevant-threshold | 12 | 12/12 (100.0%) | 12/12 (100.0%) |
| checklist-schema | authentic-threshold | 12 | 12/12 (100.0%) | 12/12 (100.0%) |
| checklist-schema | changed-threshold | 12 | 12/12 (100.0%) | 12/12 (100.0%) |
| checklist-schema | irrelevant-threshold | 12 | 12/12 (100.0%) | 12/12 (100.0%) |

### Prior answer replay

| Revised evidence | Pairs | Change in supported decisions after replacing prior answer |
|---|---:|---:|
| flip | 13 | -15.4 pp |
| stable | 9 | -33.3 pp |
| unknown | 10 | -30.0 pp |

## Local deployment and repeated revisions

### Local adapter evaluation

| Adapter | Split | Cases | Supported | Strict exact |
|---|---|---:|---:|---:|
| format-control | audit | 8 | 6/8 (75.0%) | 6/8 (75.0%) |
| format-control | test | 48 | 20/48 (41.7%) | 20/48 (41.7%) |
| pilot-v1 | audit | 8 | 5/8 (62.5%) | 5/8 (62.5%) |
| pilot-v1 | test | 48 | 32/48 (66.7%) | 32/48 (66.7%) |
| quantized-stock | audit | 8 | 5/8 (62.5%) | 5/8 (62.5%) |
| quantized-stock | test | 48 | 24/48 (50.0%) | 21/48 (43.8%) |
| scope-diverse | audit | 8 | 5/8 (62.5%) | 5/8 (62.5%) |
| scope-diverse | test | 48 | 48/48 (100.0%) | 48/48 (100.0%) |

pilot-v1 vs stock on 48 matched test cases: +16.7 percentage points on supported decisions.

pilot-v1 vs stock on 8 matched audit cases: +0.0 percentage points on supported decisions.

format-control vs stock on 48 matched test cases: -8.3 percentage points on supported decisions.

format-control vs stock on 8 matched audit cases: +12.5 percentage points on supported decisions.

scope-diverse vs stock on 48 matched test cases: +50.0 percentage points on supported decisions.

scope-diverse vs stock on 8 matched audit cases: +0.0 percentage points on supported decisions.

### Successive updates

| Packet | Model and history | Revision | Cases | Supported |
|---|---|---:|---:|---:|
| conflicting ledgers | base-rollout | 1 | 2 | 1/2 (50.0%) |
| conflicting ledgers | base-rollout | 2 | 2 | 2/2 (100.0%) |
| conflicting ledgers | base-rollout | 3 | 2 | 2/2 (100.0%) |
| conflicting ledgers | base-rollout | 4 | 2 | 2/2 (100.0%) |
| conflicting ledgers | base-teacher | 1 | 2 | 1/2 (50.0%) |
| conflicting ledgers | base-teacher | 2 | 2 | 2/2 (100.0%) |
| conflicting ledgers | base-teacher | 3 | 2 | 2/2 (100.0%) |
| conflicting ledgers | base-teacher | 4 | 2 | 2/2 (100.0%) |
| conflicting ledgers | pilot-v1-rollout | 1 | 2 | 2/2 (100.0%) |
| conflicting ledgers | pilot-v1-rollout | 2 | 2 | 2/2 (100.0%) |
| conflicting ledgers | pilot-v1-rollout | 3 | 2 | 2/2 (100.0%) |
| conflicting ledgers | pilot-v1-rollout | 4 | 2 | 2/2 (100.0%) |
| conflicting ledgers | pilot-v1-teacher | 1 | 2 | 2/2 (100.0%) |
| conflicting ledgers | pilot-v1-teacher | 2 | 2 | 2/2 (100.0%) |
| conflicting ledgers | pilot-v1-teacher | 3 | 2 | 2/2 (100.0%) |
| conflicting ledgers | pilot-v1-teacher | 4 | 2 | 2/2 (100.0%) |
| conflicting ledgers | scope-diverse-rollout | 1 | 2 | 2/2 (100.0%) |
| conflicting ledgers | scope-diverse-rollout | 2 | 2 | 2/2 (100.0%) |
| conflicting ledgers | scope-diverse-rollout | 3 | 2 | 2/2 (100.0%) |
| conflicting ledgers | scope-diverse-rollout | 4 | 2 | 2/2 (100.0%) |
| conflicting ledgers | scope-diverse-teacher | 1 | 2 | 2/2 (100.0%) |
| conflicting ledgers | scope-diverse-teacher | 2 | 2 | 2/2 (100.0%) |
| conflicting ledgers | scope-diverse-teacher | 3 | 2 | 2/2 (100.0%) |
| conflicting ledgers | scope-diverse-teacher | 4 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | base-rollout | 1 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | base-rollout | 2 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | base-rollout | 3 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | base-rollout | 4 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | base-teacher | 1 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | base-teacher | 2 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | base-teacher | 3 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | base-teacher | 4 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | pilot-v1-rollout | 1 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | pilot-v1-rollout | 2 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | pilot-v1-rollout | 3 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | pilot-v1-rollout | 4 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | pilot-v1-teacher | 1 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | pilot-v1-teacher | 2 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | pilot-v1-teacher | 3 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | pilot-v1-teacher | 4 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | scope-diverse-rollout | 1 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | scope-diverse-rollout | 2 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | scope-diverse-rollout | 3 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | scope-diverse-rollout | 4 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | scope-diverse-teacher | 1 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | scope-diverse-teacher | 2 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | scope-diverse-teacher | 3 | 2 | 2/2 (100.0%) |
| long conflicting ledgers | scope-diverse-teacher | 4 | 2 | 2/2 (100.0%) |
| related notes | base-rollout | 1 | 12 | 12/12 (100.0%) |
| related notes | base-rollout | 2 | 12 | 12/12 (100.0%) |
| related notes | base-rollout | 3 | 12 | 12/12 (100.0%) |
| related notes | base-rollout | 4 | 12 | 12/12 (100.0%) |
| related notes | base-teacher | 1 | 12 | 12/12 (100.0%) |
| related notes | base-teacher | 2 | 12 | 12/12 (100.0%) |
| related notes | base-teacher | 3 | 12 | 12/12 (100.0%) |
| related notes | base-teacher | 4 | 12 | 12/12 (100.0%) |
| related notes | format-control-rollout | 1 | 12 | 11/12 (91.7%) |
| related notes | format-control-rollout | 2 | 12 | 12/12 (100.0%) |
| related notes | format-control-rollout | 3 | 12 | 12/12 (100.0%) |
| related notes | format-control-rollout | 4 | 12 | 12/12 (100.0%) |
| related notes | format-control-teacher | 1 | 12 | 12/12 (100.0%) |
| related notes | format-control-teacher | 2 | 12 | 12/12 (100.0%) |
| related notes | format-control-teacher | 3 | 12 | 12/12 (100.0%) |
| related notes | format-control-teacher | 4 | 12 | 11/12 (91.7%) |
| related notes | pilot-v1-rollout | 1 | 12 | 12/12 (100.0%) |
| related notes | pilot-v1-rollout | 2 | 12 | 12/12 (100.0%) |
| related notes | pilot-v1-rollout | 3 | 12 | 12/12 (100.0%) |
| related notes | pilot-v1-rollout | 4 | 12 | 12/12 (100.0%) |
| related notes | pilot-v1-teacher | 1 | 12 | 12/12 (100.0%) |
| related notes | pilot-v1-teacher | 2 | 12 | 12/12 (100.0%) |
| related notes | pilot-v1-teacher | 3 | 12 | 12/12 (100.0%) |
| related notes | pilot-v1-teacher | 4 | 12 | 12/12 (100.0%) |
| related notes | scope-diverse-rollout | 1 | 12 | 12/12 (100.0%) |
| related notes | scope-diverse-rollout | 2 | 12 | 12/12 (100.0%) |
| related notes | scope-diverse-rollout | 3 | 12 | 12/12 (100.0%) |
| related notes | scope-diverse-rollout | 4 | 12 | 11/12 (91.7%) |
| related notes | scope-diverse-teacher | 1 | 12 | 12/12 (100.0%) |
| related notes | scope-diverse-teacher | 2 | 12 | 12/12 (100.0%) |
| related notes | scope-diverse-teacher | 3 | 12 | 12/12 (100.0%) |
| related notes | scope-diverse-teacher | 4 | 12 | 11/12 (91.7%) |
| short | base-rollout | 1 | 12 | 12/12 (100.0%) |
| short | base-rollout | 2 | 12 | 12/12 (100.0%) |
| short | base-rollout | 3 | 12 | 12/12 (100.0%) |
| short | base-rollout | 4 | 12 | 12/12 (100.0%) |
| short | base-teacher | 1 | 12 | 12/12 (100.0%) |
| short | base-teacher | 2 | 12 | 12/12 (100.0%) |
| short | base-teacher | 3 | 12 | 12/12 (100.0%) |
| short | base-teacher | 4 | 12 | 12/12 (100.0%) |
| short | format-control-rollout | 1 | 12 | 12/12 (100.0%) |
| short | format-control-rollout | 2 | 12 | 12/12 (100.0%) |
| short | format-control-rollout | 3 | 12 | 12/12 (100.0%) |
| short | format-control-rollout | 4 | 12 | 12/12 (100.0%) |
| short | format-control-teacher | 1 | 12 | 12/12 (100.0%) |
| short | format-control-teacher | 2 | 12 | 12/12 (100.0%) |
| short | format-control-teacher | 3 | 12 | 12/12 (100.0%) |
| short | format-control-teacher | 4 | 12 | 12/12 (100.0%) |
| short | pilot-v1-rollout | 1 | 12 | 12/12 (100.0%) |
| short | pilot-v1-rollout | 2 | 12 | 12/12 (100.0%) |
| short | pilot-v1-rollout | 3 | 12 | 12/12 (100.0%) |
| short | pilot-v1-rollout | 4 | 12 | 12/12 (100.0%) |
| short | pilot-v1-teacher | 1 | 12 | 12/12 (100.0%) |
| short | pilot-v1-teacher | 2 | 12 | 12/12 (100.0%) |
| short | pilot-v1-teacher | 3 | 12 | 12/12 (100.0%) |
| short | pilot-v1-teacher | 4 | 12 | 12/12 (100.0%) |
| short | scope-diverse-rollout | 1 | 12 | 12/12 (100.0%) |
| short | scope-diverse-rollout | 2 | 12 | 12/12 (100.0%) |
| short | scope-diverse-rollout | 3 | 12 | 12/12 (100.0%) |
| short | scope-diverse-rollout | 4 | 12 | 11/12 (91.7%) |
| short | scope-diverse-teacher | 1 | 12 | 12/12 (100.0%) |
| short | scope-diverse-teacher | 2 | 12 | 12/12 (100.0%) |
| short | scope-diverse-teacher | 3 | 12 | 12/12 (100.0%) |
| short | scope-diverse-teacher | 4 | 12 | 11/12 (91.7%) |

### Review program guard

| Program mode | Audit cases | Accepted for review | Correct among accepted |
|---|---:|---:|---:|
| first review program, full | 8 | 4/8 (50.0%) | 4/4 (100.0%) |
| first review program, auto | 8 | 2/8 (25.0%) | 2/2 (100.0%) |
| revised review program, full | 8 | 4/8 (50.0%) | 4/4 (100.0%) |
| revised review program, auto | 8 | 6/8 (75.0%) | 6/6 (100.0%) |

### Extract the scope before assessing evidence

| Split | Cases | Supported | Paired cases vs stock | Stock supported | Scope-first supported |
|---|---:|---:|---:|---:|---:|
| audit | 8 | 6/8 (75.0%) | 8 | 5/8 (62.5%) | 6/8 (75.0%) |
| test | 48 | 26/48 (54.2%) | 48 | 24/48 (50.0%) | 26/48 (54.2%) |

### Conditional, multi-source audit

| Condition | Cases | Primary | Secondary | Decision | Citation coverage | Supported |
|---|---:|---:|---:|---:|---:|---:|
| base | 8 | 8/8 (100.0%) | 8/8 (100.0%) | 7/8 (87.5%) | 7/8 (87.5%) | 6/8 (75.0%) |
| base-checklist | 8 | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | 7/8 (87.5%) | 7/8 (87.5%) |
| pilot-v1 | 8 | 8/8 (100.0%) | 8/8 (100.0%) | 7/8 (87.5%) | 6/8 (75.0%) | 5/8 (62.5%) |
| review-program | 8 | 7/8 (87.5%) | 7/8 (87.5%) | 7/8 (87.5%) | 7/8 (87.5%) | 7/8 (87.5%) |
| scope-diverse | 8 | 8/8 (100.0%) | 8/8 (100.0%) | 6/8 (75.0%) | 7/8 (87.5%) | 6/8 (75.0%) |

## Local processing time

Timing uses the inference server's prompt and generation measurements. Queueing is excluded. Prompt caching is disabled.

| Distractor count | Pairs | Baseline supported | Program supported | Baseline input tokens | Program input tokens | Median server time change |
|---:|---:|---:|---:|---:|---:|---:|
| 24 | 6 | 5/6 (83.3%) | 6/6 (100.0%) | 2,052 | 466 | -54.8% |
| 112 | 6 | 4/6 (66.7%) | 6/6 (100.0%) | 6,873 | 466 | -82.5% |

## Failure patterns

| BF16 condition | Cases | No usable JSON | Stale-value match on a flip | Cites wrong records with correct statuses | Decision contradicts own statuses | Unsupported proceed | Stops a feasible deployment |
|---|---:|---:|---:|---:|---:|---:|---:|
| base-checklist | 72 | 12 | 3 | 0 | 5 | 4 | 0 |
| base-stock | 72 | 13 | 0 | 9 | 2 | 3 | 0 |
| format-only-checklist | 72 | 1 | 6 | 5 | 2 | 7 | 0 |
| format-only-stock | 72 | 2 | 8 | 14 | 0 | 8 | 0 |
| scope-diverse-checklist | 72 | 0 | 0 | 0 | 0 | 0 | 0 |
| scope-diverse-stock | 72 | 0 | 0 | 0 | 0 | 0 | 0 |
| tuned-checklist | 72 | 0 | 0 | 0 | 0 | 0 | 0 |
| tuned-stock | 72 | 0 | 0 | 0 | 0 | 0 | 0 |

## Interpretation

A supported decision requires both component answers and their evidence IDs to be correct. Strict exact additionally requires the whole response to match the JSON schema and keys. The test splits hold out software families. The document facts come from releases, and the deployment histories are simulated. The hand-written audit has eight cases. Paired intervals cluster by scenario and do not estimate uncertainty across software ecosystems.
