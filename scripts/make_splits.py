"""Seeded, stratified, service-grouped train/val/test split with leakage checks.
Usage: python3 -I scripts/make_splits.py data/processed/IncidentIQ-RCA-v2.1-scoped.csv data/splits/v2.1 [seed]
- val/test drawn only from eval_eligible rows (in-scope, not hand-written seeds)
- all rows of the same normalized service go to the same split (prevents service-level leakage)
- any service group containing a non-eligible row goes to train
"""
import sys, os, re, json, hashlib, warnings
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

src, outdir = sys.argv[1], sys.argv[2]
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 42
os.makedirs(outdir, exist_ok=True)
df = pd.read_csv(src, dtype=str, keep_default_na=False)
df["eval_eligible"] = df.eval_eligible == "True"

norm = lambda s: re.sub(r"[^a-z0-9]+", "", s.lower())
df["service_group"] = df.service.map(norm)
grp_all_eligible = df.groupby("service_group").eval_eligible.transform("all")
pool = df[grp_all_eligible].copy()

# 8 folds -> each ~1/8 of the pool (~95 rows); fold 0 = test, fold 1 = val
with warnings.catch_warnings():
    warnings.simplefilter("ignore")  # rare classes (<8 rows) trigger a warning; handled by group logic
    sgkf = StratifiedGroupKFold(n_splits=8, shuffle=True, random_state=seed)
    folds = list(sgkf.split(pool, pool.root_cause, pool.service_group))
test_idx = set(pool.index[folds[0][1]])
val_idx = set(pool.index[folds[1][1]])
df["split"] = "train"
df.loc[list(test_idx), "split"] = "test"
df.loc[list(val_idx), "split"] = "val"

# ---------- leakage checks ----------
problems = []
for a, b in [("train", "test"), ("train", "val"), ("val", "test")]:
    shared = set(df[df.split == a].service_group) & set(df[df.split == b].service_group)
    if shared: problems.append(f"service overlap {a}/{b}: {len(shared)}")
    if set(df[df.split == a].prompt) & set(df[df.split == b].prompt): problems.append(f"identical prompt {a}/{b}")
if (df[df.split != "train"].eval_eligible == False).any(): problems.append("ineligible row in val/test")

def shingles(p):
    t = re.findall(r"[a-z0-9]+", p[p.rfind("\n") + 1:].lower())
    return set(zip(*[t[k:] for k in range(5)]))
sh = {i: shingles(p) for i, p in df.prompt.items()}
def max_sim(eval_split):
    best = (0.0, None, None)
    tr = df.index[df.split == "train"]
    for i in df.index[df.split == eval_split]:
        for j in tr:
            u = len(sh[i] | sh[j])
            if u:
                s = len(sh[i] & sh[j]) / u
                if s > best[0]: best = (s, df.incident_id[i], df.incident_id[j])
    return best
sim_test, sim_val = max_sim("test"), max_sim("val")
if sim_test[0] >= 0.5 or sim_val[0] >= 0.5: problems.append(f"near-duplicate across splits: {sim_test} {sim_val}")

# ---------- write ----------
cols = [c for c in df.columns if c != "service_group"]
for s in ["train", "val", "test"]:
    part = df[df.split == s]
    part[cols].to_csv(f"{outdir}/{s}.csv", index=False)
    part[["prompt", "completion"]].to_csv(f"{outdir}/{s}.train-format.csv", index=False)
df[["incident_id", "split"]].to_csv(f"{outdir}/split_manifest.csv", index=False)

dist = pd.crosstab(df.root_cause, df.split)[["train", "val", "test"]]
summary = {
    "source": os.path.basename(src), "source_sha256": hashlib.sha256(open(src, "rb").read()).hexdigest(),
    "seed": seed, "sizes": df.split.value_counts().to_dict(),
    "test_scope": df[df.split == "test"].domain_scope.value_counts().to_dict(),
    "max_5gram_jaccard_test_vs_train": sim_test, "max_5gram_jaccard_val_vs_train": sim_val,
    "leakage_problems": problems,
    "classes_missing_from_test": sorted(dist.index[dist.test == 0]),
    "manifest_sha256": hashlib.sha256(open(f"{outdir}/split_manifest.csv", "rb").read()).hexdigest(),
}
json.dump(summary, open(f"{outdir}/split_summary.json", "w"), indent=2, default=str)
dist.to_csv(f"{outdir}/class_distribution.csv")
print(json.dumps(summary, indent=1, default=str))
print(dist.to_string())
