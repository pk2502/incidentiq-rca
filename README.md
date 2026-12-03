# IncidentIQ-RCA

**A small model that reads an IT, DevOps or security incident and returns a structured root-cause diagnosis, citing only the evidence it was given and abstaining when the evidence isn't enough.**

Built solo by Paritosh Khubchandani for Adaption's **Adaptive Intelligence Challenge**. The model is a LoRA adapter on **Qwen/Qwen3.5-4B**, trained with Adaption **AutoScientist** on a dataset built with **Adaptive Data** and inspected with **Visualize**.

| | |
|---|---|
| Model (Hugging Face) | [paritoshuk/IncidentIQ-RCA-Qwen3.5-4B-LoRA](https://huggingface.co/paritoshuk/IncidentIQ-RCA-Qwen3.5-4B-LoRA) |
| Model (Kaggle) | [paritoshk/incidentiq-rca-qwen3.5-4b-lora](https://www.kaggle.com/models/paritoshk/incidentiq-rca-qwen3.5-4b-lora) |
| Evaluation notebook (Kaggle) | [paritoshk/incidentiq-rca-eval-base-vs-adapted-qwen3-5-4b](https://www.kaggle.com/code/paritoshk/incidentiq-rca-eval-base-vs-adapted-qwen3-5-4b) |
| Model card | [`docs/MODEL_CARD.md`](docs/MODEL_CARD.md) |
| Full evaluation report | [`reports/EVAL_REPORT.md`](reports/EVAL_REPORT.md) |

All data in this repository is **synthetic**. No real incidents, systems or people are described.

## The problem

During an incident, responders face a pile of logs, metrics and recent changes and need a fast, defensible first hypothesis. General LLMs will happily produce one, but they:
- invent a confident root cause even when the evidence doesn't support it
- cite log lines that don't exist
- get pulled in by irrelevant evidence
- return free text that tooling can't consume

IncidentIQ-RCA is trained to do the opposite. Given an incident as JSON, it returns exactly this:

```json
{
  "root_cause": "software_bug",
  "incident_category": "application",
  "confidence": "high",
  "supporting_evidence_ids": ["G1", "G2", "G3", "G4"],
  "explanation": "…grounded only in the cited evidence…",
  "next_steps": ["Roll back PR #442", "…"]
}
```

- **Labels:** 23 root causes in 10 categories ([`scripts/taxonomy.py`](scripts/taxonomy.py)).
- **Abstention:** when the evidence is inconclusive, the answer is `insufficient_evidence` with `low` confidence and no citations.

## Results

Held-out test set of 124 incidents (frozen before training; no service shared with training). Greedy decoding, identical prompt for both models, Kaggle T4.

| Metric | Majority class | Base Qwen3.5-4B | **IncidentIQ adapter** |
|---|---|---|---|
| Valid JSON (6-key schema) | 1.000 | 0.944 | **1.000** |
| Root-cause accuracy | 0.218 | 0.492 | **0.540** |
| Root-cause macro-F1 | 0.016 | 0.435 | **0.544** |
| Category accuracy | 0.218 | 0.298 | **0.621** |
| Abstention precision / recall | 0 / 0 | 0 / 0 | **0.615 / 0.800** |
| Over-confidence (`high` on low/medium-gold rows) | 1.000 | 0.722 | **0.500** |
| Evidence F1 | 0 | 0.896 | **0.912** |
| Made-up citations | 0 | 0.026 | **0.008** |
| Decoy evidence cited | 0 | 0.100 | **0.000** |
| Seconds per row (batched, T4) | n/a | 12.9 | **9.3** |

Paired bootstrap, adapter minus base: **macro-F1 +0.109, 95% CI [+0.030, +0.191], significant**. Accuracy +0.048, 95% CI [−0.048, +0.137], **not significant**.

**The honest reading.** The adapter makes the model a more *reliable and better-calibrated* incident analyst:
- always-valid structured output
- abstains when it should
- less over-confident
- ignores decoy evidence and almost never invents citations
- knows the taxonomy
- faster

It does **not** measurably improve diagnosis on ordinary incidents. On the 114 non-abstention rows, accuracy is 0.535 for base and 0.518 for the adapter. The full error analysis is in [`reports/EVAL_REPORT.md`](reports/EVAL_REPORT.md).

![Headline metrics](reports/figures/metrics_test.png)

## How the Adaption platform was used

| Step | Adaption feature | What happened |
|---|---|---|
| Expand | **Adaptive Data** | 10 hand-written seed incidents expanded to 890 rows with the "similar" row expansion; every completion enhanced and scored with the platform's quality checklist ([`data/raw/`](data/raw)). |
| Clean, scope, split, augment | (this repo) | Labels normalized from 413 free-text root causes to 23. Broken prompts repaired. 118 off-domain rows limited to training. Service-grouped splits. 256 abstention, medium-confidence and decoy-evidence examples added. Rebalanced (v4). |
| Train | **Adaptive Data** + **AutoScientist** | v4 train set uploaded and augmented. AutoScientist ran 3 iterations and picked LoRA r=32, α=64, 5 epochs, lr 6e-5 on Qwen3.5-4B (run `ffabfe58`, 2 credits). |
| Inspect | **Visualize** | Training mixture checked through Visualize (0 credits). This found that 197 of the 998 rows (~20%) are general non-incident tasks added by the platform, and that second-pass enhancement changed the root-cause label in 40.9% of pairs. So training used the audited completions. See [`reports/visualize/`](reports/visualize/). |
| Evaluate | (Kaggle) | Base vs adapter on the frozen test set ([`kaggle/incidentiq_eval.ipynb`](kaggle/incidentiq_eval.ipynb)). |

## Reproduce

Everything except model training and GPU inference reproduces locally in about a minute:

```bash
pip install -r requirements.txt
bash reproduce.sh
```

This rebuilds the full chain from the raw Adaptive Data export into a temporary folder: v2 → v2.1 → splits → augmentation → v3 → v4 → gold set. It checks **every published data file byte-for-byte**, then re-scores the saved Kaggle generations ([`eval/kaggle_v1/`](eval/kaggle_v1)) and checks every metric and confidence interval against `results.json`. Expected last line: `REPRODUCED: all data files and metrics match.`

- **GPU evaluation:** run [`kaggle/incidentiq_eval.ipynb`](kaggle/incidentiq_eval.ipynb) on Kaggle (T4, about 1.5–2 h for 124 rows × 2 models). It needs the test CSVs, `data/augment/distractor_ids_eval.csv` and the adapter as inputs. The notebook is generated by `scripts/make_eval_notebook.py`, which embeds `scripts/score_eval.py`.
- **Training:** run on Adaption AutoScientist using `data/v4/train.train-format.csv` (column mapping prompt → `original_prompt`, completion → `original_completion`). The trained weights are on Hugging Face and Kaggle.

One deliberate exception: `data/augment/selection.csv` (the list of source incidents for augmentation) is committed rather than regenerated. After `augment_select.py` ran, two of its 256 rows were swapped by hand: IIQ-0684 was relabelled and IIQ-0821 removed as out of scope (see [`docs/DECISIONS.md`](docs/DECISIONS.md)). Everything downstream is built from the committed file.

## Use the model

See [`docs/MODEL_CARD.md`](docs/MODEL_CARD.md#how-to-use) for a complete example. In short, it needs `transformers>=5.3` and `peft`. Load `Qwen/Qwen3.5-4B` with `AutoModelForImageTextToText`, apply the adapter with `PeftModel`, and build the prompt with `enable_thinking=False`. The exact instruction text is `INSTRUCTION` in [`scripts/taxonomy.py`](scripts/taxonomy.py).

## Repository layout

```
data/
  raw/          IncidentIQ-RCA-Seed-v1.csv: Adaptive Data export (890 rows, enhanced completions + checklists)
  processed/    v2 cleaned (taxonomy-normalized), v2.1 scoped
  splits/v2.1/  seeded service-grouped train/val/test + manifest
  augment/      selection, written specs (JSON) and rows, decoys, label corrections, removals, thin-class rows
  v3/, v4/      assembled datasets (v4 = what was trained and evaluated); *.train-format.csv = 2-column upload files
  gold/         44-row gold subset (2 per label, auto-selected; human review pending)
scripts/        every step of the pipeline (each file's docstring has its exact command line)
kaggle/         evaluation notebook
eval/kaggle_v1/ raw generations, per-row scores, results.json, figures from the Kaggle run
reports/        validation reports, scope review, spot-checks, evaluation report, Visualize findings
docs/           model card, decisions log, evaluation plan
release/        Kaggle model upload script
```

`scripts/check_adaption.py` reads an Adaption API key from the environment (see `.env.example`); no keys are stored in this repo.

## Limitations

- Synthetic, LLM-generated incidents and labels; not independent expert ground truth.
- 124-row test set; per-label numbers are noisy. The gold subset has not been human-reviewed yet.
- No significant accuracy gain on ordinary incidents. The adapter's tendency to over-specify `configuration_error` incidents is likely a side effect of undersampling that class in v4.
- About 20% of the training mixture was general non-incident data added during Adaptive Data augmentation.
- The model is a triage assistant: a human should verify its hypothesis. It is not for automated remediation or real security attribution.

## License

- **Code:** MIT (see [`LICENSE`](LICENSE)).
- **Data:** CC BY 4.0.
- **Model weights:** Apache 2.0, the same as the base model Qwen3.5-4B.
