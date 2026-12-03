# IncidentIQ-RCA v2: Dataset Validation Report

Generated: 2026-11-24 · Scripts: `scripts/audit_v1*.py`, `scripts/taxonomy.py`, `scripts/build_v2.py`
All data is **synthetic**: 10 hand-written seed incidents plus 880 AI-generated variations made by Adaptive Data's "similar" expansion.

## Inputs and outputs

| File | SHA-256 | Notes |
|---|---|---|
| `data/raw/IncidentIQ-RCA-Seed-v1.csv` | `dc953227…f26d75` | Original, unchanged (checksum verified after build) |
| `data/processed/IncidentIQ-RCA-v2-cleaned.csv` | `a094ca09…1de6` | Full file: 16 columns including metadata |
| `data/processed/IncidentIQ-RCA-v2-cleaned.train-format.csv` | n/a | `prompt`, `completion` only |
| `reports/root_cause_mapping_v1.csv` | n/a | 413 → 23 label map (approved 2026-11-24) |

## Previous audit: verification

| Claim | Verified? | Detail |
|---|---|---|
| 890 rows, 10 columns | ✅ | |
| 884 valid / 6 malformed completions | ✅ | All 6 were valid JSON inside a ```` ```json ```` code fence |
| No duplicate prompts | ✅ | Also no near-duplicates (word 5-gram Jaccard ≥ 0.5) |
| No missing keys | ✅ | All have the same 5 keys |
| `enhanced_completion` is the training target | ✅ | `enhanced_prompt` is empty in every row, so the pair is `prompt` → `enhanced_completion` |
| *(not reported)* Prompt JSON validity | ❌ | 7 prompts had invalid embedded JSON |

## Changes v1 → v2

1. **Code fences removed** from 6 completions (v1 rows 147, 462, 590, 632, 666, 868).
2. **7 prompts repaired** (v1 rows 13, 134, 420, 486, 604, 821, 856). The fixes were unescaped `"` inside evidence text and raw `\` in Windows registry paths. Each fix escapes only the character the parser reported. Evidence text is unchanged in meaning.
3. **Root-cause taxonomy:** 413 free-text labels mapped to 23 canonical labels. The original label is kept in `root_cause_original`.
4. **`incident_category` added** to each completion, derived from the label (10 categories).
5. **Instruction updated:** it now lists the allowed labels and categories, and states the abstention rule (`insufficient_evidence` + `low`). Without the list, a baseline model couldn't produce valid labels, which would make the comparison unfair.
6. **Abstention consistency:** 2 `insufficient_evidence` rows had confidence `medium`/`high`; both forced to `low`.
7. **Metadata columns added:** `incident_id` (IIQ-0001…), `origin`, `data_provenance`, `service`, `n_evidence`, `cites_all_evidence`, v1 checklist scores.

## Validation results on v2 (all pass)

- 890 / 890 prompts and completions parse as JSON (round-trip checked)
- Every completion has exactly 6 keys; `root_cause` and `incident_category` come from the fixed lists
- Confidence is always one of high/medium/low
- 0 cited evidence IDs that are absent from the prompt
- 0 non-abstention rows with no cited evidence; 0 duplicate evidence IDs within a prompt
- Prompts are unique

## Open issues (to address in the next steps)

| # | Issue | Size | Planned fix |
|---|---|---|---|
| 1 | Almost no abstention examples | 4 / 890 | Add ~80–100 insufficient-evidence examples |
| 2 | Confidence carries no signal | high 886, low 4, medium 0 | Add medium/low examples alongside the abstentions |
| 3 | Citing evidence is trivial | 665 / 890 (75%) cite all evidence | Add distractor-evidence examples |
| 4 | Class imbalance | `configuration_error` 251 (28%); `ml_model_data_issue` 10, `insufficient_evidence` 4 | Cap or downsample in train; stratified splits; report per-class metrics |
| 5 | Off-domain content | ~110 game/graphics/consumer prompts | Decide whether to keep, tag or drop |
| 6 | Labels are model-generated | all 880 expansion rows | Small human-reviewed gold test set; state this clearly in the docs |
| 7 | v1 checklist scores are saturated | 811 / 837 perfect | Not used as a quality filter |
| 8 | No train/val/test split yet | n/a | Seeded, stratified split; keep the 10 seeds out of test |
