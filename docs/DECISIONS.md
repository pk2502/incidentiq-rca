# Decisions

| Date | Decision | Why |
|---|---|---|
| 2026-12-03 | **Deadline confirmed: final submission window 10 Dec 18:00 – 17 Dec 23:59 IST** (HackCulture rules; 21 Dec is the winner announcement). Submissions cannot be changed once submitted. | Official participant page |
| 2026-12-03 | Ship the current adapter (option A); no second training run | Honest story is solid; publishing and docs are the remaining risk |
| 2026-12-03 | Demo app and video are optional (not required by the rules); do them only if time remains after the required deliverables | Rules require: open weights on Hugging Face AND Kaggle, model card, documentation, reproducibility, and use of Adaptive Data + AutoScientist + Visualize |
| 2026-11-24 | Working deadline is **Dec 17, 11:59 PM** until the official rules are confirmed | HackCulture page metadata shows the event ending 2026-12-21 18:29 UTC (Dec 21, 11:59 PM IST); Dec 17 is the safer date |
| 2026-11-24 | Keep the 5-key output schema and add a derived `incident_category` | Avoids regenerating 890 completions |
| 2026-11-24 | 23-label root-cause taxonomy, deterministic mapping (`scripts/taxonomy.py`) | 413 labels / 331 singletons made accuracy unmeasurable |
| 2026-11-24 | Severity, alternative hypotheses and remediation handled in the demo-app layer, not the trained model | Keeps model training data simple; fits a 1–2 h/day budget |
| 2026-11-24 | Training pair is `prompt` → `enhanced_completion` | `enhanced_prompt` is empty in v1 |
| 2026-11-24 | The allowed-label list goes into every prompt | Gives the baseline a fair chance; enables exact-match scoring |
| 2026-11-24 | Off-domain rows (118: games, graphics, consumer devices) kept for training only, excluded from val/test (`domain_scope`); IIQ-0346/0556/0396 flipped to in-scope by user | Metrics should reflect the IT/DevOps/security domain being pitched |
| 2026-11-24 | The 10 hand-written seed rows are never used for evaluation | They are the source the 880 expansions were generated from |
| 2026-11-24 | Split v2.1: seed 42, StratifiedGroupKFold (8 folds) on eligible rows grouped by normalized service; test = fold 0 (96), val = fold 1 (95), train = rest (699) | Stratified by label; no service shared across splits |
| 2026-11-24 | Augmented examples are derived only from rows in the same split | Prevents leakage via derived examples |
| 2026-11-24 | New abstention/medium examples written by Claude in this chat (option A), distractors by script; you spot-check | No credits spent; realistic wording |
| 2026-11-24 | Abstentions cite no evidence (`supporting_evidence_ids: []`); the 4 original abstention rows will be normalized the same way in v3 | Consistent target for evidence-grounding metrics |
| 2026-11-24 | Evidence IDs renumbered sequentially in every augmented prompt; no-change wording reuses phrases from the original data ("None", "No recent changes.") | Avoids shortcuts (ID gaps or order, a phrase unique to abstentions) |
| 2026-11-25 | IIQ-0330 and IIQ-0684 relabelled `memory_exhaustion` → `hardware_firmware_failure` via `data/augment/label_corrections.csv`, applied at v3 assembly (taxonomy unchanged so splits stay fixed) | Keyword mapping mis-routed `memory_configuration_incompatibility`; both rows in train |
| 2026-11-25 | Removed IIQ-0821 (crypto-mixer anonymity layer); approved by owner | Remediating it means improving a transaction-obfuscation tool; not a fit for the project |
| 2026-11-24 | Abstention means `insufficient_evidence` + confidence `low` | Consistent target for evaluating appropriate abstention |
