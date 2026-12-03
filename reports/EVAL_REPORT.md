# IncidentIQ-RCA: Evaluation Report

**Status:** final for adapter run `ffabfe58` · Generated 2026-12-03 · Replaces the 2026-12-02 report (archived in `reports/_superseded_2026-12-02/`). That report compared different models and different metrics and should not be cited.

All data is **synthetic**. Labels come from an LLM-generated dataset (10 hand-written seeds, 880 expansions) plus 156 examples written by Claude and spot-checked by the author. They are not independent expert ground truth.

## Setup

| | |
|---|---|
| Models | **Base:** `Qwen/Qwen3.5-4B` · **Adapted:** same model + LoRA adapter from Adaption AutoScientist run `ffabfe58` (r=32, α=64, 5 epochs) · **Floor:** majority class (always `configuration_error`) |
| Test set | `data/v4/test.csv`: 124 incidents, frozen before training, no service shared with training (SHA-256 `29245add…59c7d`). Includes 10 abstention, 8 medium-confidence and 10 decoy-evidence examples. Gold subset: 44 rows (2 per label, auto-selected). |
| Decoding | Greedy (temperature 0), max 640 new tokens, thinking disabled (matches the training format), identical prompt for both models |
| Hardware | Kaggle, 1× Tesla T4, bfloat16, transformers 5.25.1, peft 0.22.0 |
| Scoring | `scripts/score_eval.py`. Outputs that fail to parse or break the 6-key schema count as wrong on every metric. Re-scored locally from the raw outputs, and the numbers match exactly. |
| Reproduce | Kaggle notebook `paritoshk/incidentiq-rca-eval-base-vs-adapted-qwen3-5-4b` (Version 1); raw outputs in `eval/kaggle_v1/` |

## Headline results (124 test rows)

| Metric | Majority | Base Qwen3.5-4B | Adapted |
|---|---|---|---|
| Valid JSON (6-key schema) | 1.000 | 0.944 | **1.000** |
| Root-cause accuracy | 0.218 | 0.492 | **0.540** |
| Root-cause macro-F1 | 0.016 | 0.435 | **0.544** |
| Category accuracy | 0.218 | 0.298 | **0.621** |
| Abstention precision / recall | 0 / 0 | 0 / 0 | **0.615 / 0.800** |
| Over-confidence (`high` on low/medium-gold rows) | 1.000 | 0.722 | **0.500** |
| Evidence F1 (cited IDs vs gold) | 0 | 0.896 | **0.912** |
| Made-up citations (IDs not in prompt) | 0 | 0.026 | **0.008** |
| Decoy evidence cited (10 rows) | 0 | 0.100 | **0.000** |
| Seconds per row (batched, T4) | n/a | 12.9 | **9.3** |
| Mean output tokens | n/a | 268 | **211** |

Paired bootstrap, adapted minus base (2,000 resamples):
- Root-cause accuracy +0.048, 95% CI [−0.048, +0.137]: **not significant** (P(Δ ≤ 0) = 0.19)
- Root-cause macro-F1 +0.109, 95% CI [+0.030, +0.191]: significant

Gold subset (44 rows): accuracy 0.455 → 0.591 (95% CI [0.000, 0.295]); macro-F1 0.436 → 0.558.

![Metrics](figures/metrics_test.png)

## What the error analysis shows

**1. Base Qwen does abstain, but in an invalid format.** Base predicted `insufficient_evidence` 6 times (4 correct), but in every one of those answers it wrote `next_steps` as a string instead of a list. That violates the schema, so all 6 score as wrong. 6 of its 7 invalid outputs are these abstentions. Scored leniently (ignoring that format error), base root-cause accuracy is **0.524**, against the adapter's 0.540. The adapter's abstention advantage is real, but a large part of it is **format reliability**: it produces valid JSON exactly when abstaining, where base breaks the schema.

**2. On ordinary incidents the adapter does not diagnose better.** Excluding the 10 abstention rows (114 rows):

| | Base | Adapted | 95% CI of Δ |
|---|---|---|---|
| Root-cause accuracy | 0.535 | 0.518 | [−0.105, +0.070] |
| Root-cause macro-F1 | 0.465 | 0.539 | [−0.011, +0.158] |
| Category accuracy | 0.325 | 0.605 | n/a |

The models get different rows right: 21 rows only the adapter got right, 15 only base, 46 both, 42 neither.

**3. The category gain is largely a learned mapping.** The prompt lists the allowed categories but not which root cause belongs to which category. The adapter learned this from training data; base has to guess. Treat the category gain as "learned the taxonomy", not "better diagnosis".

**4. The adapter's errors.**
- *False abstentions (5).* Three are incidents with genuinely mixed evidence (for example IIQ-0412: a validator rejection, a storage latency spike and a connection timeout at once). One is a medium-confidence row where abstaining is arguable. One (IIQ-0048, a clear rate-limit breach in the evidence) is a plain mistake.
- *Missed abstentions (2).* IIQ-0635-A and IIQ-0302-A were answered confidently.
- *Most common confusion:* real `configuration_error` incidents predicted as a more specific label (`network_connectivity` ×4, `security_policy_misconfiguration` ×3). This is a likely side effect of undersampling `configuration_error` from 206 to 80 training rows in v4.
- *Base's most common confusions:* `software_bug` → `data_migration_schema_error` (×4) and `security_policy_misconfiguration` → `software_bug` (×4).

![Per-label F1](figures/per_label_f1.png)

## Honest summary

The AutoScientist adapter makes Qwen3.5-4B a **more reliable and better-calibrated incident analyst**:
- always valid structured output
- abstains when evidence is insufficient (recall 0.80)
- less over-confident
- ignores decoy evidence and almost never invents citations
- learns the incident taxonomy
- about 28% faster

It does **not** measurably improve root-cause diagnosis on ordinary incidents. The headline accuracy gain (+4.8 points) is not statistically significant, and most of it comes from abstention rows where base breaks the output format.

## Limitations

- 124 test rows; most labels have fewer than 10 test rows, so per-label F1 is noisy (labels with n < 3 are flagged).
- Synthetic, LLM-generated labels; some test labels are debatable (see the false-abstention examples).
- The gold subset was auto-selected (2 per label) and has **not** been human-reviewed yet.
- AutoScientist's own 56.25% pairwise win rate (target 70%) is a different metric, judged by the platform, and is not comparable to these numbers.
- Single run, single seed; no comparison with larger general models (for example gemma-4-31b-it) under this exact protocol.
