"""Print compact source incidents for a slice of the augmentation selection.
Usage: python3 -I scripts/show_sources.py <split> <aug_type> <start> <end>"""
import sys, json, pandas as pd
split, kind, a, b = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
sel = pd.read_csv("data/augment/selection.csv", dtype=str)
sel = sel[(sel.split == split) & (sel.aug_type == kind)].iloc[a:b]
df = pd.read_csv(f"data/splits/v2.1/{split}.csv", dtype=str, keep_default_na=False).set_index("incident_id")
T = lambda x: x if isinstance(x, str) else json.dumps(x)
for _, s in sel.iterrows():
    r = df.loc[s.source_id]; inc = json.loads(r.prompt[r.prompt.rfind("\n")+1:]); c = json.loads(r.completion)
    print(f"### {s.source_id} [{r.root_cause}] {T(inc['service'])[:50]} | {r.domain_scope}")
    print(" SYM:", T(inc["symptoms"])[:200]); print(" CHG:", T(inc.get("recent_changes", ""))[:180])
    for e in inc["evidence"]: print(f"  {e['id']}: {T(e['text'])[:150]}")
    print(" CITED:", c["supporting_evidence_ids"])
