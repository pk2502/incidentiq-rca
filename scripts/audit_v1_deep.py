import sys, json, re, collections
import pandas as pd
df = pd.read_csv(sys.argv[1], dtype=str, keep_default_na=False)
def prompt_obj(p):
    i = p.find("{")
    try: return json.loads(p[i:]), p[:i].strip()
    except Exception as e: return None, p[:i].strip()
instr = collections.Counter(); pkeys = collections.Counter(); pfail=[]
ungrounded=[]; nev=collections.Counter(); kinds=collections.Counter(); all_cited=0
for i,r in df.iterrows():
    o, ins = prompt_obj(r.prompt); instr[ins]+=1
    if o is None: pfail.append(i); continue
    pkeys[tuple(sorted(o))]+=1
    ev = o.get("evidence",[]); nev[len(ev)]+=1
    for e in ev: kinds[e.get("kind")]+=1
    ids={str(e.get("id")) for e in ev}
    try: c=json.loads(r.enhanced_completion)
    except: continue
    cited=c.get("supporting_evidence_ids") or []
    if set(map(str,cited))==ids and ids: all_cited+=1
    miss=[x for x in cited if str(x) not in ids]
    if miss: ungrounded.append((i,miss,sorted(ids)))
print("prompt JSON parse failures:", pfail)
print("instruction variants:", len(instr)); [print("  ",n,repr(k[:140])) for k,n in instr.most_common(3)]
print("prompt keysets:", pkeys.most_common(4))
print("evidence count per prompt:", dict(sorted(nev.items())))
print("distinct evidence kinds:", len(kinds), kinds.most_common(12))
print("rows citing ids NOT in prompt:", len(ungrounded)); [print("  ",u) for u in ungrounded[:8]]
print("rows citing ALL evidence ids:", all_cited)
print("\n--- malformed rows ---")
for i in [147,462,590,632,666,868]:
    print(i, repr(df.enhanced_completion[i][:300])); print()
print("--- seed rows (expand_row_source empty) ---")
seed=df[df.expand_row_source==""]
print(seed.incident_id.tolist())
print("completion == enhanced_completion for seeds:", (seed.completion.str.strip()==seed.enhanced_completion.str.strip()).sum())
print("seed completion sample:", seed.completion.iloc[0][:350])
# near-dup: symptom text similarity
from difflib import SequenceMatcher
svc=collections.Counter()
for p in df.prompt:
    o,_=prompt_obj(p); 
    if o: svc[o.get("service")]+=1
print("\ndistinct services:", len(svc), " most common:", svc.most_common(5))
# explanation boilerplate
expl=collections.Counter()
for v in df.enhanced_completion:
    try: c=json.loads(v)
    except: continue
    expl[" ".join(c.get("explanation","").split()[:6])]+=1
    ns=c.get("next_steps")
print("top explanation openings:", expl.most_common(5))
