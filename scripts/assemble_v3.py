"""Assemble IncidentIQ-RCA v3 = v2.1 splits + augmentation, with label corrections and removals,
then run the full validation + leakage suite. Exits non-zero on any failure.
Usage: python3 -I scripts/assemble_v3.py data/splits/v2.1 data/augment data/v3"""
import sys, os, re, json, hashlib, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from taxonomy import CATEGORY, INSTRUCTION

splits_dir, aug_dir, out_dir = sys.argv[1:4]
os.makedirs(out_dir, exist_ok=True)
COLS = ["incident_id", "split", "origin", "aug_type", "source_id", "data_provenance", "domain_scope", "service",
        "n_evidence", "root_cause", "incident_category", "confidence", "eval_eligible", "prompt", "completion"]
changes = collections.defaultdict(list)

# ---------- base ----------
base = pd.concat([pd.read_csv(f"{splits_dir}/{s}.csv", dtype=str, keep_default_na=False).assign(split=s)
                  for s in ["train", "val", "test"]], ignore_index=True)
removals = pd.read_csv(f"{aug_dir}/row_removals.csv", dtype=str)
drop = set(removals.incident_id)
changes["removed"] = sorted(drop & set(base.incident_id))
base = base[~base.incident_id.isin(drop)].copy()

corr = pd.read_csv(f"{aug_dir}/label_corrections.csv", dtype=str)
for _, c in corr.iterrows():
    m = base.incident_id == c.incident_id
    assert m.sum() == 1 and base.loc[m, "root_cause"].item() == c.old, c.incident_id
    comp = json.loads(base.loc[m, "completion"].item())
    comp["root_cause"], comp["incident_category"] = c.new, CATEGORY[c.new]
    base.loc[m, ["root_cause", "incident_category", "completion"]] = [c.new, CATEGORY[c.new], json.dumps(comp, ensure_ascii=False)]
    changes["relabelled"].append((c.incident_id, c.old, c.new))

# normalize original abstentions: cite nothing, confidence low
for i in base.index[base.root_cause == "insufficient_evidence"]:
    comp = json.loads(base.at[i, "completion"])
    if comp["supporting_evidence_ids"] or comp["confidence"] != "low":
        changes["abstain_normalized"].append((base.at[i, "incident_id"], comp["supporting_evidence_ids"], comp["confidence"]))
        comp["supporting_evidence_ids"], comp["confidence"] = [], "low"
        base.at[i, "completion"] = json.dumps(comp, ensure_ascii=False); base.at[i, "confidence"] = "low"

base["aug_type"] = ""; base["source_id"] = ""
base["eval_eligible"] = base.eval_eligible.astype(str)

# ---------- augmentation ----------
dis = pd.read_csv(f"{aug_dir}/distractors.csv", dtype=str, keep_default_na=False)
wr = pd.read_csv(f"{aug_dir}/written_all.csv", dtype=str, keep_default_na=False)
aug = pd.concat([dis, wr], ignore_index=True)
bad_src = aug.source_id.isin(drop) | (aug.get("donor_id", pd.Series("", index=aug.index)).fillna("").isin(drop))
assert not bad_src.any(), "augmentation uses a removed row"
aug["eval_eligible"] = (aug.split != "train") & (aug.domain_scope == "in_scope")
aug["eval_eligible"] = aug.eval_eligible.astype(str)
df = pd.concat([base[COLS], aug[COLS]], ignore_index=True)
df["origin"] = df.origin.replace({"": "synthetic_expansion"})

# ---------- validation ----------
errors = []
def E(i, msg): errors.append((df.at[i, "incident_id"], msg))
B = lambda p: json.loads(p[p.rfind("\n") + 1:])
KEYS = {"root_cause", "incident_category", "confidence", "supporting_evidence_ids", "explanation", "next_steps"}
dis_ids = dict(zip(dis.incident_id, dis.distractor_ids))
for i, r in df.iterrows():
    if not r.prompt.startswith(INSTRUCTION + "\n"): E(i, "instruction mismatch")
    try: inc = B(r.prompt); c = json.loads(r.completion)
    except Exception as ex: E(i, f"json: {ex}"); continue
    if set(c) != KEYS: E(i, f"keys {set(c) ^ KEYS}")
    if c["root_cause"] not in CATEGORY: E(i, "bad root_cause")
    if CATEGORY.get(c["root_cause"]) != c["incident_category"]: E(i, "category mismatch")
    if c["confidence"] not in {"high", "medium", "low"}: E(i, "bad confidence")
    if (c["root_cause"], c["incident_category"], c["confidence"]) != (r.root_cause, r.incident_category, r.confidence): E(i, "metadata != completion")
    ev = [str(e["id"]) for e in inc.get("evidence", [])]
    if len(ev) != len(set(ev)): E(i, "dup evidence ids")
    if int(r.n_evidence) != len(ev): E(i, "n_evidence mismatch")
    if not set(c["supporting_evidence_ids"]) <= set(ev): E(i, "cites unknown id")
    if c["root_cause"] == "insufficient_evidence":
        if c["supporting_evidence_ids"] or c["confidence"] != "low": E(i, "abstain must be low + cite nothing")
    elif not c["supporting_evidence_ids"]: E(i, "diagnosis cites nothing")
    if r.aug_type == "medium" and c["confidence"] != "medium": E(i, "medium aug not medium")
    if r.aug_type == "distractor" and set(dis_ids[r.incident_id].split(",")) & set(c["supporting_evidence_ids"]): E(i, "cites distractor")
    if not c["explanation"].strip() or len(c["next_steps"]) < 2: E(i, "thin completion")
if not df.incident_id.is_unique: errors.append(("*", "duplicate incident_id"))
if not df.prompt.is_unique: errors.append(("*", f"duplicate prompts: {df.prompt.duplicated().sum()}"))
if (df[df.split != "train"].domain_scope != "in_scope").any(): errors.append(("*", "off-domain row in val/test"))
if (df[df.split != "train"].origin == "seed_handwritten").any(): errors.append(("*", "seed row in val/test"))

# leakage: service groups and near-duplicates across splits
norm = lambda s: re.sub(r"[^a-z0-9]+", "", str(s).lower())
df["_g"] = df.service.map(norm)
for a, b in [("train", "val"), ("train", "test"), ("val", "test")]:
    sh = set(df[df.split == a]._g) & set(df[df.split == b]._g)
    if sh: errors.append(("*", f"service overlap {a}/{b}: {sorted(sh)[:5]}"))
def shingles(p):
    t = re.findall(r"[a-z0-9]+", p[p.rfind("\n") + 1:].lower()); return set(zip(*[t[k:] for k in range(5)]))
S = {i: shingles(p) for i, p in df.prompt.items()}
def max_sim(ev_split):
    best = (0.0, None, None); tr = list(df.index[df.split == "train"])
    for i in df.index[df.split == ev_split]:
        for j in tr:
            u = len(S[i] | S[j])
            if u and (s := len(S[i] & S[j]) / u) > best[0]: best = (round(s, 3), df.at[i, "incident_id"], df.at[j, "incident_id"])
    return best
sim = {"test_vs_train": max_sim("test"), "val_vs_train": max_sim("val")}
if max(sim["test_vs_train"][0], sim["val_vs_train"][0]) >= 0.5: errors.append(("*", f"near-dup across splits {sim}"))
df = df.drop(columns="_g")

if errors:
    for e in errors[:50]: print("ERROR", e)
    print(f"{len(errors)} errors"); sys.exit(1)

# ---------- write ----------
for s in ["train", "val", "test"]:
    p = df[df.split == s]
    p.to_csv(f"{out_dir}/{s}.csv", index=False)
    p[["prompt", "completion"]].to_csv(f"{out_dir}/{s}.train-format.csv", index=False)
df.to_csv(f"{out_dir}/IncidentIQ-RCA-v3-all.csv", index=False)
sha = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()
stats = {
    "rows": len(df), "sizes": df.split.value_counts().to_dict(),
    "by_split_origin": {s: df[df.split == s].origin.value_counts().to_dict() for s in ["train", "val", "test"]},
    "confidence_by_split": {s: df[df.split == s].confidence.value_counts().to_dict() for s in ["train", "val", "test"]},
    "root_cause_by_split": pd.crosstab(df.root_cause, df.split)[["train", "val", "test"]].to_dict(orient="index"),
    "category_by_split": pd.crosstab(df.incident_category, df.split)[["train", "val", "test"]].to_dict(orient="index"),
    "cites_all_evidence_share": {s: round(float(df[df.split == s].apply(lambda r: set(json.loads(r.completion)["supporting_evidence_ids"]) == {str(e["id"]) for e in B(r.prompt)["evidence"]} and r.root_cause != "insufficient_evidence", axis=1).mean()), 3) for s in ["train", "val", "test"]},
    "max_cross_split_similarity": sim, "changes": changes, "validation_errors": 0,
    "sha256": {f: sha(f"{out_dir}/{f}") for f in ["train.csv", "val.csv", "test.csv", "IncidentIQ-RCA-v3-all.csv"]},
}
json.dump(stats, open(f"{out_dir}/v3_stats.json", "w"), indent=2, default=str)
print(json.dumps({k: stats[k] for k in ["rows", "sizes", "by_split_origin", "confidence_by_split", "cites_all_evidence_share", "max_cross_split_similarity", "changes"]}, indent=1, default=str))
