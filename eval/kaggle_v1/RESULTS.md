# IncidentIQ-RCA evaluation results

Generated 2026-12-02 20:15 UTC on Tesla T4 (torch.bfloat16), transformers 5.25.1, peft 0.22.0.
Test set SHA-256 `29245add8629d529a9c078712249239f9b503f1bb28da6dcef73031604559c7d`; adapter SHA-256 `efd624fb01d70509b5a0d6c9aaa194671e1b71a902c7b8d4468ba33ac0c84383`.
Decoding: greedy (temperature 0), max 640 new tokens, thinking disabled. RUN_LIMIT = None.
All data is synthetic. Outputs that fail to parse or violate the schema are scored as wrong.

## test subset (124 rows)

| Metric | Majority class | Base Qwen3.5-4B | Adapted (LoRA) |
|---|---|---|---|
| schema_valid_rate | 1.000 | 0.944 | 1.000 |
| root_cause_accuracy | 0.218 | 0.492 | 0.540 |
| root_cause_macro_f1 | 0.016 | 0.435 | 0.544 |
| category_accuracy | 0.218 | 0.298 | 0.621 |
| category_macro_f1 | 0.036 | 0.304 | 0.612 |
| abstention_precision | 0.000 | 0.000 | 0.615 |
| abstention_recall | 0.000 | 0.000 | 0.800 |
| overconfidence_rate | 1.000 | 0.722 | 0.500 |
| confidence_accuracy | 0.855 | 0.831 | 0.887 |
| evidence_precision | 0.000 | 0.912 | 0.936 |
| evidence_recall | 0.000 | 0.881 | 0.890 |
| evidence_f1 | 0.000 | 0.896 | 0.912 |
| hallucinated_citation_rate | 0.000 | 0.026 | 0.008 |
| distractor_citation_rate | 0.000 | 0.100 | 0.000 |

Paired bootstrap, adapted minus base (2,000 resamples): root-cause accuracy delta 95% CI [-0.048, 0.137], macro-F1 delta 95% CI [0.030, 0.191], P(accuracy delta <= 0) = 0.188.

## gold subset (44 rows)

| Metric | Majority class | Base Qwen3.5-4B | Adapted (LoRA) |
|---|---|---|---|
| schema_valid_rate | 1.000 | 0.955 | 1.000 |
| root_cause_accuracy | 0.045 | 0.455 | 0.591 |
| root_cause_macro_f1 | 0.004 | 0.436 | 0.558 |
| category_accuracy | 0.045 | 0.273 | 0.682 |
| category_macro_f1 | 0.009 | 0.255 | 0.645 |
| abstention_precision | 0.000 | 0.000 | 0.500 |
| abstention_recall | 0.000 | 0.000 | 1.000 |
| overconfidence_rate | 1.000 | 0.500 | 0.000 |
| confidence_accuracy | 0.955 | 0.932 | 0.955 |
| evidence_precision | 0.000 | 0.907 | 0.940 |
| evidence_recall | 0.000 | 0.863 | 0.887 |
| evidence_f1 | 0.000 | 0.884 | 0.913 |
| hallucinated_citation_rate | 0.000 | 0.000 | 0.000 |
| distractor_citation_rate | n/a | n/a | n/a |

Paired bootstrap, adapted minus base (2,000 resamples): root-cause accuracy delta 95% CI [0.000, 0.295], macro-F1 delta 95% CI [-0.001, 0.260], P(accuracy delta <= 0) = 0.044.

## Latency (batched, batch size 8)

- Base: {'sec_per_row_batched_mean': 12.93, 'new_tokens_mean': 267.7}
- Adapted: {'sec_per_row_batched_mean': 9.34, 'new_tokens_mean': 211.1}

Abstention counts (test): {"majority": {"gold": 10, "predicted": 0, "correct": 0}, "base": {"gold": 10, "predicted": 0, "correct": 0}, "adapted": {"gold": 10, "predicted": 13, "correct": 8}}
