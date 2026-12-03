"""Assemble IncidentIQ-RCA v4 = v3 base + thin-class upsampling + configuration_error undersampling.
Changes from v3:
  - row_removals_v4.csv: removes 126 configuration_error rows (41 off-domain + 20 in-scope duplicates + 65 synthetic)
  - thin_class_rows.csv: adds 29 new synthetic rows (database_connection_exhaustion +11, dns_error +9, ml_model_data_issue +9)
Runs the full validation + leakage suite. Exits non-zero on any failure.
Usage: python3 -I scripts/assemble_v4.py data/v3 data/augment data/v4
"""
import sys, os, re, json, hashlib, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from taxonomy import CATEGORY, INSTRUCTION

v3_dir, aug_dir, out_dir = sys.argv[1:4]
os.makedirs(out_dir, exist_ok=True)
COLS = ["incident_id", "split", "origin", "aug_type", "source_id", "data_provenance", "domain_scope", "service",
        "n_evidence", "root_cause", "incident_category", "confidence", "eval_eligible", "prompt", "completion"]
changes = collections.defaultdict(list)

# ---------- base: load v3-all, then apply removals ----------
base = pd.read_csv(f"{v3_dir}/IncidentIQ-RCA-v3-all.csv", dtype=str, keep_default_na=False)

removals = pd.read_csv(f"{aug_dir}/row_removals_v4.csv", dtype=str)
drop = set(removals.incident_id)
actually_dropped = drop & set(base.incident_id)
changes["removed_v4"] = sorted(actually_dropped)
missing = drop - set(base.incident_id)
if missing:
    print(f"WARNING: {len(missing)} removal IDs not found in v3: {sorted(missing)[:10]}")
base = base[~base.incident_id.isin(drop)].copy()
print(f"Removed {len(actually_dropped)} rows; base now {len(base)} rows")

# ---------- thin-class additions ----------
thin = pd.read_csv(f"{aug_dir}/thin_class_rows.csv", dtype=str, keep_default_na=False)
thin["eval_eligible"] = "False"  # all train rows
changes["added_thin_class"] = thin["incident_id"].tolist()

df = pd.concat([base[COLS], thin[COLS]], ignore_index=True)
print(f"After thin-class additions: {len(df)} rows")

# ---------- validation ----------
errors = []
def E(i, msg): errors.append((df.at[i, "incident_id"], msg))
B = lambda p: json.loads(p[p.rfind("\n") + 1:])
KEYS = {"root_cause", "incident_category", "confidence", "supporting_evidence_ids", "explanation", "next_steps"}

# Load distractor IDs for the cites-distractor check (from v3 augment data)
dis_path = f"{aug_dir}/distractors.csv"
dis_ids = {}
if os.path.exists(dis_path):
    dis_df = pd.read_csv(dis_path, dtype=str, keep_default_na=False)
    dis_ids = dict(zip(dis_df.incident_id, dis_df.distractor_ids))

for i, r in df.iterrows():
    if not r.prompt.startswith(INSTRUCTION + "\n"): E(i, "instruction mismatch")
    try:
        inc = B(r.prompt)
        c = json.loads(r.completion)
    except Exception as ex:
        E(i, f"json: {ex}"); continue
    if set(c) != KEYS: E(i, f"keys {set(c) ^ KEYS}")
    if c["root_cause"] not in CATEGORY: E(i, "bad root_cause")
    if CATEGORY.get(c["root_cause"]) != c["incident_category"]: E(i, "category mismatch")
    if c["confidence"] not in {"high", "medium", "low"}: E(i, "bad confidence")
    if (c["root_cause"], c["incident_category"], c["confidence"]) != (r.root_cause, r.incident_category, r.confidence):
        E(i, "metadata != completion")
    ev = [str(e["id"]) for e in inc.get("evidence", [])]
    if len(ev) != len(set(ev)): E(i, "dup evidence ids")
    if int(r.n_evidence) != len(ev): E(i, "n_evidence mismatch")
    if not set(c["supporting_evidence_ids"]) <= set(ev): E(i, "cites unknown id")
    if c["root_cause"] == "insufficient_evidence":
        if c["supporting_evidence_ids"] or c["confidence"] != "low":
            E(i, "abstain must be low + cite nothing")
    elif not c["supporting_evidence_ids"]:
        E(i, "diagnosis cites nothing")
    if r.aug_type == "medium" and c["confidence"] != "medium": E(i, "medium aug not medium")
    if r.aug_type == "distractor" and r.incident_id in dis_ids:
        if set(dis_ids[r.incident_id].split(",")) & set(c["supporting_evidence_ids"]):
            E(i, "cites distractor")
    if not c["explanation"].strip() or len(c["next_steps"]) < 2: E(i, "thin completion")

if not df.incident_id.is_unique:
    errors.append(("*", f"duplicate incident_ids: {df[df.incident_id.duplicated()].incident_id.tolist()[:5]}"))
if not df.prompt.is_unique:
    errors.append(("*", f"duplicate prompts: {df.prompt.duplicated().sum()}"))
if (df[df.split != "train"].domain_scope != "in_scope").any():
    errors.append(("*", "off-domain row in val/test"))
if (df[df.split != "train"].origin == "seed_handwritten").any():
    errors.append(("*", "seed row in val/test"))

# leakage: service overlap across splits
norm = lambda s: re.sub(r"[^a-z0-9]+", "", str(s).lower())
df["_g"] = df.service.map(norm)
for a, b in [("train", "val"), ("train", "test"), ("val", "test")]:
    sh = set(df[df.split == a]._g) & set(df[df.split == b]._g)
    if sh: errors.append(("*", f"service overlap {a}/{b}: {sorted(sh)[:5]}"))

# leakage: 5-gram similarity across splits
def shingles(p):
    t = re.findall(r"[a-z0-9]+", p[p.rfind("\n") + 1:].lower())
    return set(zip(*[t[k:] for k in range(5)])) if len(t) >= 5 else set()

print("Computing cross-split similarity (this may take ~60s)...")
S = {i: shingles(p) for i, p in df.prompt.items()}
def max_sim(ev_split):
    best = (0.0, None, None)
    tr = list(df.index[df.split == "train"])
    for i in df.index[df.split == ev_split]:
        si = S[i]
        if not si: continue
        for j in tr:
            sj = S[j]
            if not sj: continue
            u = len(si | sj)
            if u:
                s = len(si & sj) / u
                if s > best[0]:
                    best = (round(s, 3), df.at[i, "incident_id"], df.at[j, "incident_id"])
    return best

sim = {"test_vs_train": max_sim("test"), "val_vs_train": max_sim("val")}
if max(sim["test_vs_train"][0], sim["val_vs_train"][0]) >= 0.5:
    errors.append(("*", f"near-dup across splits {sim}"))
df = df.drop(columns="_g")

if errors:
    for e in errors[:50]: print("ERROR", e)
    print(f"{len(errors)} errors total"); sys.exit(1)

print("All validation checks passed.")

# ---------- write ----------
for s in ["train", "val", "test"]:
    p = df[df.split == s]
    p.to_csv(f"{out_dir}/{s}.csv", index=False)
    p[["prompt", "completion"]].to_csv(f"{out_dir}/{s}.train-format.csv", index=False)
df.to_csv(f"{out_dir}/IncidentIQ-RCA-v4-all.csv", index=False)

sha = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()
stats = {
    "rows": len(df),
    "sizes": df.split.value_counts().to_dict(),
    "by_split_origin": {s: df[df.split == s].origin.value_counts().to_dict() for s in ["train", "val", "test"]},
    "confidence_by_split": {s: df[df.split == s].confidence.value_counts().to_dict() for s in ["train", "val", "test"]},
    "root_cause_by_split": pd.crosstab(df.root_cause, df.split)[["train", "val", "test"]].to_dict(orient="index"),
    "category_by_split": pd.crosstab(df.incident_category, df.split)[["train", "val", "test"]].to_dict(orient="index"),
    "cites_all_evidence_share": {
        s: round(float(df[df.split == s].apply(
            lambda r: set(json.loads(r.completion)["supporting_evidence_ids"]) == {str(e["id"]) for e in B(r.prompt)["evidence"]}
                     and r.root_cause != "insufficient_evidence", axis=1).mean()), 3)
        for s in ["train", "val", "test"]
    },
    "max_cross_split_similarity": sim,
    "changes_from_v3": changes,
    "validation_errors": 0,
    "sha256": {f: sha(f"{out_dir}/{f}") for f in ["train.csv", "val.csv", "test.csv", "IncidentIQ-RCA-v4-all.csv"]},
}
json.dump(stats, open(f"{out_dir}/v4_stats.json", "w"), indent=2, default=str)
print(json.dumps({k: stats[k] for k in ["rows", "sizes", "root_cause_by_split", "max_cross_split_similarity", "changes_from_v3"]}, indent=1, default=str))
