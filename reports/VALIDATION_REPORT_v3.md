# IncidentIQ-RCA v3: Dataset Validation Report

Generated 2026-11-25 by `scripts/assemble_v3.py` (exits non-zero on any failure). All data is **synthetic**.

## Composition

| Split | Base rows | Distractor | Abstention | Medium | **Total** |
|---|---|---|---|---|---|
| train | 698 (incl. 10 seeds, 118 off-domain) | 80 | 70 | 50 | **898** |
| val | 95 | 10 | 10 | 8 | **123** |
| test | 96 | 10 | 10 | 8 | **124** |
| **All** | 889 | 100 | 90 | 66 | **1,145** |

Confidence (train / val / test): high 774 / 105 / 106 · medium 50 / 8 / 8 · low 74 / 10 / 10.
v2 had 886 high, 4 low and 0 medium.

Share of diagnoses that simply cite every evidence item: train 62%, val 64%, test 57% (v2: 75%).

## Changes from v2.1

- **Removed:** IIQ-0821 (crypto-mixer anonymity layer). Remediating it would mean improving a transaction-obfuscation tool.
- **Relabelled:** IIQ-0330 and IIQ-0684 changed from `memory_exhaustion` to `hardware_firmware_failure`. The keyword mapping had mis-routed their original label `memory_configuration_incompatibility`.
- **Normalized:** the 4 original abstention rows now cite no evidence and have confidence `low`.
- **Added:** 256 examples. 100 distractor examples were made by script; 156 abstention and medium-confidence examples were written in this chat, spot-checked by the project owner and approved.

## Checks (all pass)

- Every prompt starts with the same instruction, and every prompt and completion parses as JSON
- Exactly 6 keys per completion; `root_cause` and `incident_category` come from the fixed lists and match each other and the metadata columns
- Cited evidence IDs exist in the prompt; no duplicate IDs within a prompt; `n_evidence` matches the prompt
- Abstentions are `low` and cite nothing; every diagnosis cites at least one item; medium examples are `medium`; distractor items are never cited
- Unique incident IDs and unique prompts
- Val and test contain no off-domain rows and no seed rows
- **Leakage:** no service appears in more than one split. The highest word overlap (5-word sequences) between a test or val prompt and any training prompt is 0.12 / 0.16, against a threshold of 0.5
- Each new example comes from an incident in the same split

## Known limitations (to state honestly in the submission)

- Labels are LLM-generated, apart from the 10 seed incidents and the 156 written examples. They are not independent ground truth.
- `configuration_error` makes up 23% of training rows; `database_connection_exhaustion` has only 9 training rows.
- Some classes have only 1–2 test rows (storage_io_failure, dns_error, ml_model_data_issue, …), so per-class test metrics for them will be noisy.
- The written abstention and medium-confidence explanations use a consistent closing phrase. It's a deliberate answer format and gives no shortcut from the prompt.
