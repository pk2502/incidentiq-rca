# IncidentIQ-RCA v4: Dataset Validation Report

Generated 2026-12-01 by `scripts/assemble_v4.py` (exits non-zero on any failure). All data is **synthetic**.

## Composition

| Split | Rows |
|---|---|
| train | **801** |
| val | 123 |
| test | 124 |
| **All** | **1,048** |

## Changes from v3

### configuration_error undersampling (−126 train rows)
Removed 126 `configuration_error` training rows in three tiers:
- 41 off-domain rows (games, smart devices, automotive, consumer electronics) — these were already train-only
- 20 in-scope duplicate-service rows (kept one row per unique service)
- 65 additional in-scope `synthetic_expansion` rows (lowest IIQ IDs, to maximise retained diversity)

Result: `configuration_error` dropped from 206 (22.9%) to **80 (10.0%)** of train rows.
Val and test `configuration_error` counts are unchanged (27 / 27) — only training distribution was adjusted.

### Thin-class upsampling (+29 train rows)
Added 29 new `synthetic_expansion` rows for the three thinnest classes:

| Class | v3 train | v4 train | Added |
|---|---|---|---|
| `database_connection_exhaustion` | 9 | 20 | +11 |
| `dns_error` | 13 | 22 | +9 |
| `ml_model_data_issue` | 13 | 22 | +9 |

All new rows use fresh services not present in any other split. Each row has 4 evidence items, high confidence, in-scope domain, and a full explanation (200+ chars) with 3 next-steps.

## v4 Train label distribution

| Label | Count | Share |
|---|---|---|
| configuration_error | 80 | 10.0% |
| insufficient_evidence | 74 | 9.2% |
| software_bug | 69 | 8.6% |
| capacity_resource_exhaustion | 56 | 7.0% |
| hardware_firmware_failure | 54 | 6.7% |
| network_connectivity | 53 | 6.6% |
| security_policy_misconfiguration | 39 | 4.9% |
| concurrency_race_condition | 31 | 3.9% |
| dependency_version_incompatibility | 30 | 3.7% |
| auth_credential_error | 29 | 3.6% |
| database_performance | 26 | 3.2% |
| memory_exhaustion | 26 | 3.2% |
| cache_failure | 23 | 2.9% |
| disk_storage_exhaustion | 23 | 2.9% |
| third_party_dependency_failure | 23 | 2.9% |
| certificate_tls_error | 22 | 2.7% |
| data_migration_schema_error | 22 | 2.7% |
| dns_error | 22 | 2.7% |
| ml_model_data_issue | 22 | 2.7% |
| time_sync_error | 21 | 2.6% |
| database_connection_exhaustion | 20 | 2.5% |
| deployment_regression | 20 | 2.5% |
| storage_io_failure | 16 | 2.0% |

## Checks (all pass)

- Every prompt starts with the correct instruction; every prompt and completion parses as JSON
- Exactly 6 keys per completion; `root_cause` and `incident_category` from fixed lists and consistent with metadata
- Cited evidence IDs exist in the prompt; no duplicate IDs within a prompt; `n_evidence` matches
- Abstentions are `low` and cite nothing; every diagnosis cites at least one item; medium examples are `medium`; distractor items never cited
- Unique incident IDs and unique prompts
- Val and test contain no off-domain rows and no seed rows
- **Leakage (service):** no service normalises to the same string across any two splits
- **Leakage (5-gram):** max word-sequence overlap test-vs-train 0.124, val-vs-train 0.157 (threshold 0.5) — identical to v3

## Known limitations (unchanged from v3)

- Labels are LLM-generated except for the 10 seed incidents and the 156 written augmentation examples. They are not independent ground truth.
- `storage_io_failure` still has only 16 train rows and 1 test row; per-class test metrics for it will be noisy.
- Some classes (dns_error, third_party_dependency_failure) have only 1–3 test rows.
- The written abstention and medium-confidence explanations share a consistent closing phrase (deliberate format, not a shortcut from the prompt).
