# Adaption Visualize: training-data analysis

Run 2026-12-03 on the Adaption platform (Visualize chat), dataset `incident_diagnosis_json (augmented)` (dataset ID `b6526513-76df-43ca-8c6a-45c321a50b50`, 998 rows). Charts were saved on the platform and exported here. Cost: 0 credits (balance 1,228.99 before and after).

Note: the AutoScientist run `ffabfe58` reports training dataset ID `e7da7ebb-…`, which differs from this dataset's ID. The label counts below match our v4 train split exactly, so this is the same data or a sibling version of it.

## 1. Root-cause distribution (`01_root_cause_distribution.png`)
801 rows carry a root-cause label, covering all 23 taxonomy labels. Largest: `configuration_error` 80, `insufficient_evidence` 74, `software_bug` 69. Smallest: `storage_io_failure` 16. Matches `data/v4/train.csv` exactly and confirms the v4 rebalancing (configuration_error cut from 206 to 80).

## 2. Confidence levels (`02_confidence_levels.png`)
Of all 998 rows: high 68.0%, low 7.4%, medium 4.8%; the remaining ~20% are the 197 non-incident rows (no confidence field). 74 rows are `insufficient_evidence`.

## 3. Original vs enhanced completions (`03_original_vs_enhanced.png`: the platform's image export came out blank, numbers missing; use the figures below, or a screenshot of the chart saved on the platform)
Across 801 paired rows, Adaptive Data's enhanced completions:
- explanations 441 → 520 characters on average (+79)
- next steps 3.66 → 4.03 per answer (+0.37)
- **root-cause label changed in 328 of 801 pairs (40.9%)**

Training used `original_completion` (AutoScientist column mapping), i.e. our audited, taxonomy-normalized labels, not the enhanced ones.

## 4. Incident categories (`04_incident_categories.png`)
infrastructure 175, network 118, application 100, …, external 23, ml_system 22.

## 5. The 197 rows without a root cause
These are **not incidents**. They are general tasks present in the augmented dataset: 98 architecture/design prompts (for example "Design a scalable SaaS. Scenario 5236."), 22 implementation plans, 5 coding, 4 analysis/strategy, and 68 other questions (including general LLM advice). 122 use an "### Instruction / Input / Response" template. They did not come from the IncidentIQ dataset. They must be disclosed in the model card as part of the training mixture (about 20% of rows).
