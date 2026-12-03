"""Read-only audit of IncidentIQ-RCA-Seed-v1.csv. Usage: python3 -I scripts/audit_v1.py <csv>"""
import sys, json, re, collections
import pandas as pd

path = sys.argv[1]
df = pd.read_csv(path, dtype=str, keep_default_na=False)
print("shape", df.shape)
print("columns", list(df.columns))
for c in df.columns:
    s = df[c]
    nonempty = (s.str.strip() != "").sum()
    lens = s.str.len()
    print(f"  {c:24s} nonempty={nonempty:4d} len[min/med/max]={lens.min()}/{int(lens.median())}/{lens.max()} uniq={s.nunique()}")

def parse(s):
    s = s.strip()
    if not s:
        return None, "empty"
    try:
        return json.loads(s), None
    except Exception as e:
        return None, str(e)[:80]

for col in ["completion", "enhanced_completion"]:
    ok, bad, empty = 0, [], 0
    keysets = collections.Counter()
    for i, v in df[col].items():
        o, err = parse(v)
        if err == "empty":
            empty += 1
        elif err:
            bad.append((i, err))
        else:
            ok += 1
            keysets[tuple(sorted(o.keys())) if isinstance(o, dict) else type(o).__name__] += 1
    print(f"\n{col}: valid={ok} malformed={len(bad)} empty={empty}")
    for k, n in keysets.most_common(8):
        print("   keys", n, k)
    for i, e in bad[:10]:
        print("   BAD row", i, e)

print("\nprompt dup:", df["prompt"].duplicated().sum(), " enhanced_prompt dup (nonempty):",
      df.loc[df.enhanced_prompt.str.strip() != "", "enhanced_prompt"].duplicated().sum())
print("incident_id dup:", df["incident_id"].duplicated().sum(), " sample ids:", df.incident_id.head(5).tolist())
print("expand_row_source:", df.expand_row_source.value_counts().head(10).to_dict())
print("score dist:", df.checklist_total_score.value_counts().head(10).to_dict(), " max:", df.checklist_max_score.value_counts().to_dict())

# Training pair coverage: which prompt col pairs with enhanced_completion
ep = df.enhanced_prompt.str.strip() != ""
ec = df.enhanced_completion.str.strip() != ""
pc = df.completion.str.strip() != ""
print(f"\nrows w/ enhanced_prompt={ep.sum()} enhanced_completion={ec.sum()} completion={pc.sum()} both_ep_ec={(ep&ec).sum()}")

# Field-level checks on enhanced_completion
rc, conf, ev_bad, abstain = collections.Counter(), collections.Counter(), 0, 0
ungrounded = []
for i, r in df.iterrows():
    o, err = parse(r.enhanced_completion)
    if not isinstance(o, dict):
        continue
    rc[str(o.get("root_cause"))] += 1
    conf[str(o.get("confidence"))] += 1
    prompt = r.enhanced_prompt if r.enhanced_prompt.strip() else r.prompt
    ids_in_prompt = set(re.findall(r"EVD-\d+", prompt))
    cited = o.get("supporting_evidence_ids") or []
    missing = [c for c in cited if c not in ids_in_prompt]
    if missing:
        ev_bad += 1
        ungrounded.append((i, missing[:3]))
    if not cited or str(o.get("root_cause")).lower() in {"insufficient_evidence", "unknown", "inconclusive"}:
        abstain += 1
print(f"\nroot_cause distinct={len(rc)}; top:", rc.most_common(25))
print("singleton root_causes:", sum(1 for v in rc.values() if v == 1))
print("confidence:", dict(conf))
print("rows citing evidence ids absent from prompt:", ev_bad, ungrounded[:5])
print("abstention-like rows:", abstain)
