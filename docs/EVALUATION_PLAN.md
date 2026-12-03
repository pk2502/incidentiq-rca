# Evaluation Plan

Status: **plan only. No results yet.** Every number here will be filled in from actual runs of a reproducible script; nothing is estimated.

## Test set
`data/v3/test.csv`: 124 rows, frozen. The manifest and SHA-256 are in `data/v3/v3_stats.json`.
- 96 base incidents, 10 abstention, 8 medium-confidence and 10 distractor examples
- In-scope only; no service shared with training
- A 40–50 row human-reviewed gold subset will be drawn from it later (marked `gold=true`)

## Models compared (same prompts, same test set)
1. **Majority-class baseline:** always predicts `configuration_error` / `configuration` / `high`. On test that gives root-cause accuracy 27/124 = **21.8%**. Anything below this is meaningless.
2. **Base model:** the untuned model AutoScientist starts from, given the identical prompt.
3. **Adapted model:** the AutoScientist output.

## Metrics
| Metric | Definition |
|---|---|
| JSON validity | % of outputs that parse and contain exactly the 6 keys, with allowed values |
| Root-cause accuracy | exact match on `root_cause` |
| **Root-cause macro-F1** | F1 per label, averaged with equal weight (headline metric, chosen because of class imbalance) |
| Category accuracy / macro-F1 | same, on `incident_category` |
| Per-label precision / recall / F1 | reported for all 23 labels; labels with fewer than 3 test rows are flagged as noisy |
| Abstention precision / recall | treating `insufficient_evidence` as the positive class |
| Over-confidence rate | % of abstention and medium rows answered with `high` |
| Evidence grounding: precision / recall | cited IDs vs gold cited IDs |
| Hallucinated citation rate | % of outputs citing an ID that is not in the prompt |
| Distractor citation rate | % of distractor rows where a distractor ID is cited |
| Latency | median and p95 seconds per request, on stated hardware |
| Model size | parameters and size on disk of the exported weights |

Remediation relevance (`next_steps`) is judged on the gold subset only, by hand, with a 0–2 rubric.

## Rules
- Same prompt, decoding settings (temperature 0) and test set for every model
- Outputs that fail to parse are scored as wrong on every metric, never dropped
- All raw model outputs are saved alongside the scores
- Results report the hardware, date, model IDs and dataset hash
