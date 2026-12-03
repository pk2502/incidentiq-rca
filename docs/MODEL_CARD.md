---
license: apache-2.0
base_model: Qwen/Qwen3.5-4B
library_name: peft
pipeline_tag: text-generation
language:
  - en
tags:
  - lora
  - peft
  - incident-response
  - root-cause-analysis
  - devops
  - sre
  - structured-output
  - abstention
  - adaption
  - autoscientist
---

# IncidentIQ-RCA: Qwen3.5-4B LoRA for incident root-cause analysis

A LoRA adapter for **Qwen/Qwen3.5-4B** that turns an IT, DevOps or security incident (symptoms, evidence items, recent changes) into a strict JSON diagnosis. The output gives a root cause, an incident category, a confidence level, the evidence IDs it relies on, an explanation and next steps. When the evidence does not support a conclusion, the model **abstains** instead of guessing.

Built by Paritosh Khubchandani for Adaption's **Adaptive Intelligence Challenge**. The training data was prepared with **Adaptive Data**, the adapter was trained with **AutoScientist** (run `ffabfe58`), and the training mixture was inspected with **Visualize**.

> **All data is synthetic.** Do not use this model as the only basis for production incident decisions. See *Limitations*.

## Results at a glance

Held-out test set of 124 incidents. No service in the test set appears in training. Greedy decoding with an identical prompt for every model. Scored on Kaggle on a T4 GPU.

| Metric | Majority class | Base Qwen3.5-4B | **This adapter** |
|---|---|---|---|
| Valid JSON (6-key schema) | 1.000 | 0.944 | **1.000** |
| Root-cause accuracy | 0.218 | 0.492 | **0.540** |
| Root-cause macro-F1 | 0.016 | 0.435 | **0.544** |
| Category accuracy | 0.218 | 0.298 | **0.621** |
| Abstention precision / recall | 0 / 0 | 0 / 0 | **0.615 / 0.800** |
| Over-confidence (says `high` when gold is low/medium) | 1.000 | 0.722 | **0.500** |
| Evidence F1 (cited IDs vs gold) | 0 | 0.896 | **0.912** |
| Made-up citations (IDs not in the prompt) | 0 | 0.026 | **0.008** |
| Decoy evidence cited (10 rows) | 0 | 0.100 | **0.000** |
| Seconds per row (batched, T4) | n/a | 12.9 | **9.3** |

Paired bootstrap, adapter minus base, 2,000 resamples:
- **Macro-F1: +0.109, 95% CI [+0.030, +0.191]. Significant.**
- Accuracy: +0.048, 95% CI [−0.048, +0.137]. **Not significant.**

![Headline metrics](figures/metrics_test.png)

### What this means

The adapter makes the base model a **more reliable and better-calibrated incident analyst**:
- it always produces valid structured output
- it abstains when evidence is insufficient
- it is less over-confident
- it ignores decoy evidence and almost never cites evidence that doesn't exist
- it has learned the incident taxonomy
- it is about 28% faster

It does **not** measurably improve diagnosis on ordinary incidents. Excluding the 10 abstention rows, accuracy is 0.535 for base and 0.518 for the adapter (95% CI of the difference [−0.105, +0.070]). Part of the abstention gain is format: base did abstain 6 times, but wrote `next_steps` as a string, which breaks the schema. Scored leniently, base accuracy is 0.524.

Most common adapter error: real `configuration_error` incidents predicted as a more specific label (`network_connectivity`, `security_policy_misconfiguration`). This is likely a side effect of undersampling `configuration_error` from 206 to 80 training rows.

![Per-label F1](figures/per_label_f1.png)
![Adapter confusion matrix](figures/confusion_adapted.png)

## Output format

```json
{
  "root_cause": "software_bug",
  "incident_category": "application",
  "confidence": "high",
  "supporting_evidence_ids": ["G1", "G2", "G3", "G4"],
  "explanation": "…grounded in the cited evidence…",
  "next_steps": ["Roll back PR #442", "…"]
}
```

- **23 root causes:** auth_credential_error, cache_failure, capacity_resource_exhaustion, certificate_tls_error, concurrency_race_condition, configuration_error, data_migration_schema_error, database_connection_exhaustion, database_performance, dependency_version_incompatibility, deployment_regression, disk_storage_exhaustion, dns_error, hardware_firmware_failure, insufficient_evidence, memory_exhaustion, ml_model_data_issue, network_connectivity, security_policy_misconfiguration, software_bug, storage_io_failure, third_party_dependency_failure, time_sync_error.
- **10 categories:** abstain, application, change_management, configuration, data_store, external, infrastructure, ml_system, network, security.
- **Abstention:** `root_cause: "insufficient_evidence"`, `incident_category: "abstain"`, `confidence: "low"`.

## How to use

Requires `transformers>=5.3` (Qwen3.5 is a multimodal architecture) and `peft`. **Disable thinking.** The adapter was trained on outputs with an empty think block, so `enable_thinking=False` is required to match training.

```python
import json, torch
from transformers import AutoTokenizer, AutoModelForImageTextToText
from peft import PeftModel

BASE = "Qwen/Qwen3.5-4B"
ADAPTER = "paritoshuk/IncidentIQ-RCA-Qwen3.5-4B-LoRA"

tok = AutoTokenizer.from_pretrained(ADAPTER)
base = AutoModelForImageTextToText.from_pretrained(BASE, torch_dtype=torch.bfloat16, device_map="auto")
model = PeftModel.from_pretrained(base, ADAPTER).eval()

INSTRUCTION = (
    'Diagnose this incident. Return JSON with root_cause, incident_category, confidence, '
    'supporting_evidence_ids, explanation, next_steps. Use only cited evidence and abstain if '
    'inconclusive (root_cause "insufficient_evidence", confidence "low").\n'
    "Allowed root_cause values: auth_credential_error, cache_failure, capacity_resource_exhaustion, "
    "certificate_tls_error, concurrency_race_condition, configuration_error, data_migration_schema_error, "
    "database_connection_exhaustion, database_performance, dependency_version_incompatibility, "
    "deployment_regression, disk_storage_exhaustion, dns_error, hardware_firmware_failure, "
    "insufficient_evidence, memory_exhaustion, ml_model_data_issue, network_connectivity, "
    "security_policy_misconfiguration, software_bug, storage_io_failure, third_party_dependency_failure, "
    "time_sync_error.\n"
    "Allowed incident_category values: abstain, application, change_management, configuration, "
    "data_store, external, infrastructure, ml_system, network, security."
)

incident = {
    "service": "API Gateway",
    "symptoms": "Random 502 Bad Gateway errors for /v1/user profile requests",
    "evidence": [
        {"id": "G1", "kind": "log", "text": "Upstream connection reset by peer"},
        {"id": "G2", "kind": "metric", "text": "User-Service Pod restarts: 12 in last hour"},
        {"id": "G3", "kind": "log", "text": "Liveness probe failed: /healthz returned 500"},
        {"id": "G4", "kind": "log", "text": "Panic: nil pointer dereference in user_profile.go:142"},
    ],
    "recent_changes": "Merged PR #442 (profile picture optimization)",
}

messages = [{"role": "user", "content": INSTRUCTION + "\n" + json.dumps(incident)}]
prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
inputs = tok(prompt, return_tensors="pt").to(model.device)
out = model.generate(**inputs, max_new_tokens=640, do_sample=False)
print(tok.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True))
```

## Training

| | |
|---|---|
| Method | LoRA SFT via Adaption **AutoScientist** (run `ffabfe58`) |
| Base | `Qwen/Qwen3.5-4B` |
| LoRA | r = 32, α = 64; targets q, k, v, o, gate, up, down projections |
| Schedule | 5 epochs, learning rate 6e-5, 105 optimizer steps |
| Column mapping | prompt → `original_prompt`, completion → `original_completion` |
| AutoScientist internal win rate | 0.5625 (platform target 0.70). This is a pairwise judge metric and is not comparable to the table above. |

### Training data

The base data is **IncidentIQ-RCA**, a synthetic incident dataset built for this project:
- **Source:** 10 hand-written seed incidents, expanded to 890 rows with **Adaptive Data**'s "similar" row expansion; completions are Adaptive Data's enhanced completions, each scored with its quality checklist. On top of that, 156 abstention and medium-confidence examples were written by Claude and spot-checked by the author, and 100 decoy-evidence examples (an irrelevant evidence item added) were generated by script.
- **Cleaning:** labels were normalized to a 23-label, 10-category taxonomy, with hand corrections. Evidence IDs were renumbered so that ID order and gaps give no hints. Phrasing unique to abstention rows was removed.
- **Splits:** grouped by service with seed 42, so no service is shared between train and test. Train 801, test 124.
- **Rebalancing (v4):** `configuration_error` was undersampled from 206 to 80 rows, and 29 rows were added for thin classes.

For training, the final v4 dataset was uploaded to Adaption and augmented again by **Adaptive Data**. Two findings from inspecting it with **Visualize** need disclosing:

1. **The training mixture includes 197 non-incident rows, about 20% of the 998-row augmented dataset.** These are general tasks the platform added: 98 architecture/design prompts, 22 implementation plans, and 68 other questions. They were not part of IncidentIQ and they carry no incident labels.
2. **The second-pass enhanced completions were not used for training.** On the uploaded v4 data, Adaptive Data's enhanced completions changed the root-cause label in 40.9% of pairs (328 of 801). The adapter was trained on the v4 completions as uploaded, which carry the audited, taxonomy-normalized labels.

![Root-cause distribution in training data](figures/01_root_cause_distribution.png)

## Evaluation protocol

- The test set was frozen before training (SHA-256 prefix `29245add`). It contains 124 rows, including 10 abstention, 8 medium-confidence and 10 decoy-evidence examples.
- Any output that fails to parse or breaks the 6-key schema counts as wrong on every metric.
- Raw outputs were re-scored offline, and the scores matched exactly.
- Reproduction notebook: Kaggle `paritoshk/incidentiq-rca-eval-base-vs-adapted-qwen3-5-4b`.

## Limitations

- **Synthetic, LLM-generated labels.** They are not independent expert ground truth, and some test labels are debatable.
- **Small test set.** 124 rows, and most labels have fewer than 10 test rows, so per-label F1 is noisy. The 44-row gold subset was auto-selected and has not yet been human-reviewed.
- **No significant accuracy gain.** The accuracy improvement is not statistically significant. The gains are in reliability, calibration and evidence handling.
- **Abstention errors.** The adapter abstains wrongly about 4% of the time, sometimes on clear evidence, and occasionally answers confidently when it should abstain.
- **Narrow evaluation.** Single run, single seed. There is no comparison against larger general models under this protocol.
- **Inputs.** English only. The model expects incidents in the JSON structure shown above.

## Intended use

Use it as a triage assistant that proposes a root cause with cited evidence for a human responder to verify. Do not use it for automated remediation without human review, or for real security-incident attribution.

## Citation

```
@misc{incidentiq-rca-2026,
  title  = {IncidentIQ-RCA: an abstaining incident root-cause adapter for Qwen3.5-4B},
  author = {Paritosh Khubchandani},
  year   = {2026},
  note   = {Adaption Adaptive Intelligence Challenge}
}
```
