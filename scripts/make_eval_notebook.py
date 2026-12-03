"""Generate kaggle/incidentiq_eval.ipynb (base Qwen3.5-4B vs AutoScientist LoRA on the frozen test set).
Usage: python3 scripts/make_eval_notebook.py scripts/score_eval.py out.ipynb"""
import sys, json

score_src = open(sys.argv[1]).read()
out = sys.argv[2]
cells = []
md = lambda s: cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
code = lambda s: cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# IncidentIQ-RCA: base vs adapted evaluation

Compares **base `Qwen/Qwen3.5-4B`** with the **same model plus the AutoScientist LoRA adapter** (run `ffabfe58`) on the frozen
IncidentIQ-RCA test set: 124 synthetic incidents, of which 44 form the gold subset.

* Same prompts, same decoding (greedy, i.e. temperature 0) and same scoring for both models; thinking mode is off, matching how the adapter was trained.
* Outputs that don't parse or break the schema count as wrong on every metric. Nothing is dropped.
* Every raw output is saved next to the scores.
* Also reports a **majority-class baseline** (always `configuration_error`) as the floor.

**Before running:** Settings → Accelerator **GPU T4 x2** (one GPU is used), Internet **On**, and add the `incidentiq-eval-inputs` dataset as input.
Run the cells in order. Set `RUN_LIMIT = 4` first for a smoke test (about 5 minutes), check the printed outputs, then set it to `None` and run everything.
""")

code(r"""
!pip install -q -U "transformers>=5.3" "peft>=0.17" accelerate 2>&1 | tail -2
import transformers, peft, torch
print("transformers", transformers.__version__, "| peft", peft.__version__, "| torch", torch.__version__)
print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "NONE - enable a GPU accelerator")
""")

code(r"""
import os, glob, json, time, hashlib, datetime
import pandas as pd

RUN_LIMIT = 4            # 4 = smoke test; None = full 124-row run
BATCH_SIZE = 8
MAX_NEW_TOKENS = 640     # longest gold answer is ~1,400 chars (~400 tokens)
BASE_MODEL = "Qwen/Qwen3.5-4B"
DTYPE = torch.bfloat16 if torch.cuda.is_available() and torch.cuda.is_bf16_supported() else torch.float16
OUT = "/kaggle/working"
os.makedirs(f"{OUT}/figures", exist_ok=True)

def find(name):
    hits = glob.glob(f"/kaggle/input/**/{name}", recursive=True)
    assert hits, f"{name} not found under /kaggle/input - did you add the incidentiq-eval-inputs dataset?"
    return hits[0]

TEST_CSV = find("test.csv")
GOLD_CSV = find("gold_test.csv")
DIS_CSV = find("distractor_ids_eval.csv")
ADAPTER_DIR = os.path.dirname(find("adapter_config.json"))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
print("test:", TEST_CSV, sha(TEST_CSV)[:16])
print("adapter:", ADAPTER_DIR, sha(f"{ADAPTER_DIR}/adapter_model.safetensors")[:16])
print("dtype:", DTYPE)
""")

code("# --- scoring module (identical to scripts/score_eval.py in the repo) ---\n" + score_src)

code(r"""
test = pd.read_csv(TEST_CSV, dtype=str, keep_default_na=False)
gold_ids = set(pd.read_csv(GOLD_CSV, dtype=str, keep_default_na=False).incident_id)
dis = {r.incident_id: set(r.distractor_ids.split(",")) for r in pd.read_csv(DIS_CSV, dtype=str).itertuples() if r.split == "test"}
assert len(test) == 124 and gold_ids <= set(test.incident_id) and len(gold_ids) == 44
run_rows = test if RUN_LIMIT is None else test.head(RUN_LIMIT)
print(f"test {len(test)} rows | gold {len(gold_ids)} | distractor rows {len(dis)} | running on {len(run_rows)}")
""")

code(r"""
from transformers import AutoTokenizer, AutoModelForImageTextToText
from peft import PeftModel

tok = AutoTokenizer.from_pretrained(ADAPTER_DIR)   # tokenizer + chat template saved with the adapter
tok.padding_side = "left"
if tok.pad_token is None:
    tok.pad_token = tok.eos_token

t0 = time.time()
base = AutoModelForImageTextToText.from_pretrained(BASE_MODEL, dtype=DTYPE, device_map={"": 0})
model = PeftModel.from_pretrained(base, ADAPTER_DIR)
model.eval()
for k in ("temperature", "top_p", "top_k"):
    setattr(model.generation_config, k, None)
print(f"loaded in {time.time()-t0:.0f}s | GPU mem {torch.cuda.memory_allocated()/1e9:.1f} GB")

def render(prompt):
    s = tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                add_generation_prompt=True, enable_thinking=False)
    assert s.endswith("<think>\n\n</think>\n\n"), "thinking must be disabled to match training format"
    return s

print(render(test.prompt[0])[-300:])
""")

code(r"""
def generate_all(rows, tag, use_adapter):
    # Greedy generation with per-row checkpointing to OUT/raw_outputs_<tag>.jsonl (safe to re-run after a crash).
    path = f"{OUT}/raw_outputs_{tag}.jsonl"
    done = {}
    if os.path.exists(path):
        for line in open(path):
            r = json.loads(line); done[r["incident_id"]] = r
    todo = rows[~rows.incident_id.isin(done)].copy()
    todo["_len"] = todo.prompt.str.len()
    todo = todo.sort_values("_len")              # similar lengths per batch = less padding
    print(f"[{tag}] {len(done)} done, {len(todo)} to go")
    with open(path, "a") as f:
        for i in range(0, len(todo), BATCH_SIZE):
            b = todo.iloc[i:i + BATCH_SIZE]
            enc = tok([render(p) for p in b.prompt], return_tensors="pt", padding=True).to(0)
            t = time.time()
            with torch.no_grad():
                if use_adapter:
                    out = model.generate(**enc, max_new_tokens=MAX_NEW_TOKENS, do_sample=False, pad_token_id=tok.pad_token_id)
                else:
                    with model.disable_adapter():
                        out = model.generate(**enc, max_new_tokens=MAX_NEW_TOKENS, do_sample=False, pad_token_id=tok.pad_token_id)
            dt = time.time() - t
            texts = tok.batch_decode(out[:, enc.input_ids.shape[1]:], skip_special_tokens=True)
            for iid, txt, ids in zip(b.incident_id, texts, out[:, enc.input_ids.shape[1]:]):
                n_tok = int((ids != tok.pad_token_id).sum())
                rec = {"incident_id": iid, "output": txt, "batch_seconds": round(dt, 2), "batch_size": len(b), "new_tokens": n_tok}
                f.write(json.dumps(rec) + "\n"); done[iid] = rec
            f.flush()
            print(f"  [{tag}] {min(i+BATCH_SIZE, len(todo))}/{len(todo)}  {dt:.0f}s/batch")
    return {k: v["output"] for k, v in done.items()}, done

out_base, meta_base = generate_all(run_rows, "base", use_adapter=False)
out_adapted, meta_adapted = generate_all(run_rows, "adapted", use_adapter=True)
""")

code(r"""
# Eyeball a few outputs before trusting any number
for iid in list(run_rows.incident_id)[:3]:
    print("=" * 100, "\n", iid, "| expected:", run_rows.set_index("incident_id").root_cause[iid])
    print("--- BASE ---\n", out_base[iid][:700])
    print("--- ADAPTED ---\n", out_adapted[iid][:700])
""")

code(r"""
rows = run_rows.reset_index(drop=True)
subsets = {"test": rows, "gold": rows[rows.incident_id.isin(gold_ids)].reset_index(drop=True)}
systems = {"majority": majority_outputs(rows), "base": out_base, "adapted": out_adapted}

results, per_row = {}, {}
for sname, sdf in subsets.items():
    for m, outs in systems.items():
        met, d = score(sdf, outs, dis)
        results[(sname, m)] = met; per_row[(sname, m)] = d

def latency(meta):
    s = [v["batch_seconds"] / v["batch_size"] for v in meta.values()]
    toks = [v["new_tokens"] for v in meta.values()]
    return {"sec_per_row_batched_mean": round(sum(s) / len(s), 2), "new_tokens_mean": round(sum(toks) / len(toks), 1)}

boot = {s: paired_bootstrap(per_row[(s, "base")], per_row[(s, "adapted")], n_boot=2000) for s in subsets}
METRICS = ["schema_valid_rate", "root_cause_accuracy", "root_cause_macro_f1", "category_accuracy", "category_macro_f1",
           "abstention_precision", "abstention_recall", "overconfidence_rate", "confidence_accuracy",
           "evidence_precision", "evidence_recall", "evidence_f1", "hallucinated_citation_rate", "distractor_citation_rate"]
for s in subsets:
    tbl = pd.DataFrame({m: {k: results[(s, m)][k] for k in METRICS} for m in systems}).round(3)
    print(f"\n### {s} ({results[(s, 'base')]['n_rows']} rows)\n", tbl.to_string())
    print("paired bootstrap (adapted - base):", {k: (tuple(round(x, 3) for x in v) if isinstance(v, tuple) else round(v, 3)) for k, v in boot[s].items()})
print("\nlatency base:", latency(meta_base), "| adapted:", latency(meta_adapted))
""")

code(r"""
import matplotlib.pyplot as plt
C = {"majority": "#9c9c9c", "base": "#257de0", "adapted": "#f47230"}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e6e6e6", "axes.axisbelow": True})

def bars(subset, fname, title):
    keys = ["root_cause_accuracy", "root_cause_macro_f1", "category_accuracy", "evidence_f1", "abstention_recall", "schema_valid_rate"]
    names = ["Root-cause\naccuracy", "Root-cause\nmacro-F1", "Category\naccuracy", "Evidence\nF1", "Abstention\nrecall", "Valid\nJSON"]
    fig, ax = plt.subplots(figsize=(10, 4.2)); w = 0.26
    for j, m in enumerate(["majority", "base", "adapted"]):
        xs = [i + (j - 1) * w for i in range(len(keys))]
        vals = [results[(subset, m)][k] for k in keys]
        ax.bar(xs, vals, w - 0.02, color=C[m], label={"majority": "Majority class", "base": "Base Qwen3.5-4B", "adapted": "Adapted (LoRA)"}[m])
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.015, f"{v:.2f}", ha="center", va="bottom", fontsize=8, color="#333333")
    ax.set_xticks(range(len(keys))); ax.set_xticklabels(names); ax.set_ylim(0, 1.1); ax.set_ylabel("Score (0-1)")
    ax.set_title(title, loc="left"); ax.legend(frameon=False, ncol=3, loc="upper left", bbox_to_anchor=(0, -0.18))
    fig.tight_layout(); fig.savefig(f"{OUT}/figures/{fname}", dpi=160); plt.show()

n_t = results[("test", "base")]["n_rows"]
bars("test", "metrics_test.png", f"IncidentIQ-RCA test set ({n_t} synthetic incidents): base vs adapted")

pl_b, pl_a = per_label(per_row[("test", "base")]), per_label(per_row[("test", "adapted")])
pl = pl_b[["label", "support", "f1"]].merge(pl_a[["label", "f1"]], on="label", suffixes=("_base", "_adapted"))
pl["delta"] = pl.f1_adapted - pl.f1_base
pl = pl.sort_values("f1_adapted")
fig, ax = plt.subplots(figsize=(9, 8)); y = range(len(pl))
ax.barh([i + 0.2 for i in y], pl.f1_base, 0.38, color=C["base"], label="Base Qwen3.5-4B")
ax.barh([i - 0.2 for i in y], pl.f1_adapted, 0.38, color=C["adapted"], label="Adapted (LoRA)")
ax.set_yticks(list(y)); ax.set_yticklabels([f"{l}  (n={s})" for l, s in zip(pl.label, pl.support)], fontsize=8)
ax.set_xlim(0, 1.05); ax.set_xlabel("F1 on test set"); ax.set_title("Per-label root-cause F1 (labels with n<3 are noisy)", loc="left", pad=28)
ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2); fig.tight_layout(); fig.savefig(f"{OUT}/figures/per_label_f1.png", dpi=160); plt.show()

from collections import Counter
d = per_row[("test", "adapted")]
labs = sorted(set(d.gold_root_cause)); cols = labs + ["__invalid__"]
cm = pd.DataFrame(0, index=labs, columns=cols)
for g, p in zip(d.gold_root_cause, d.pred_root_cause):
    cm.loc[g, p if p in cols else "__invalid__"] += 1
norm = cm.div(cm.sum(axis=1), axis=0)
fig, ax = plt.subplots(figsize=(11, 9)); im = ax.imshow(norm.values, cmap="Blues", vmin=0, vmax=1)
ax.set_xticks(range(len(cols))); ax.set_xticklabels(cols, rotation=90, fontsize=7); ax.set_yticks(range(len(labs))); ax.set_yticklabels(labs, fontsize=7)
for i in range(len(labs)):
    for j in range(len(cols)):
        if cm.values[i, j]: ax.text(j, i, cm.values[i, j], ha="center", va="center", fontsize=6, color="white" if norm.values[i, j] > 0.5 else "#333333")
ax.set_xlabel("Predicted"); ax.set_ylabel("Expected"); ax.set_title("Adapted model confusion matrix (test set, counts; shade = row share)", loc="left")
fig.colorbar(im, fraction=0.03); fig.tight_layout(); fig.savefig(f"{OUT}/figures/confusion_adapted.png", dpi=160); plt.show()
pl.round(3).to_csv(f"{OUT}/per_label_f1.csv", index=False)
""")

code(r"""
def fmt(v): return "n/a" if v != v else f"{v:.3f}"
lines = ["# IncidentIQ-RCA evaluation results", "",
         f"Generated {datetime.datetime.utcnow():%Y-%m-%d %H:%M} UTC on {torch.cuda.get_device_name(0)} ({DTYPE}), "
         f"transformers {transformers.__version__}, peft {peft.__version__}.",
         f"Test set SHA-256 `{sha(TEST_CSV)}`; adapter SHA-256 `{sha(ADAPTER_DIR + '/adapter_model.safetensors')}`.",
         f"Decoding: greedy (temperature 0), max {MAX_NEW_TOKENS} new tokens, thinking disabled. RUN_LIMIT = {RUN_LIMIT}.",
         "All data is synthetic. Outputs that fail to parse or violate the schema are scored as wrong.", ""]
for s in subsets:
    n = results[(s, "base")]["n_rows"]
    lines += [f"## {s} subset ({n} rows)", "", "| Metric | Majority class | Base Qwen3.5-4B | Adapted (LoRA) |", "|---|---|---|---|"]
    lines += [f"| {k} | {fmt(results[(s,'majority')][k])} | {fmt(results[(s,'base')][k])} | {fmt(results[(s,'adapted')][k])} |" for k in METRICS]
    b = boot[s]
    lines += ["", f"Paired bootstrap, adapted minus base (2,000 resamples): root-cause accuracy delta 95% CI "
              f"[{b['accuracy_delta_ci95'][0]:.3f}, {b['accuracy_delta_ci95'][1]:.3f}], macro-F1 delta 95% CI "
              f"[{b['macro_f1_delta_ci95'][0]:.3f}, {b['macro_f1_delta_ci95'][1]:.3f}], P(accuracy delta <= 0) = {b['p_accuracy_delta_le_0']:.3f}.", ""]
lines += ["## Latency (batched, batch size %d)" % BATCH_SIZE, "", f"- Base: {latency(meta_base)}", f"- Adapted: {latency(meta_adapted)}", "",
          "Abstention counts (test): " + json.dumps({m: results[('test', m)]['abstention_counts'] for m in systems}), ""]
open(f"{OUT}/RESULTS.md", "w").write("\n".join(lines))
json.dump({f"{s}/{m}": v for (s, m), v in results.items()} | {"bootstrap": boot, "latency": {"base": latency(meta_base), "adapted": latency(meta_adapted)}},
          open(f"{OUT}/results.json", "w"), indent=1, default=float)
for (s, m), d in per_row.items():
    d.to_csv(f"{OUT}/per_row_{s}_{m}.csv", index=False)
print("\n".join(lines))
print("\nFiles:", sorted(os.listdir(OUT)))
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                    "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
for c in nb["cells"]:
    c["source"] = c["source"].splitlines(keepends=True)
json.dump(nb, open(out, "w"), indent=1)
print("wrote", out, len(cells), "cells")
