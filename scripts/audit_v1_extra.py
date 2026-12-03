import sys, json, re, collections
import pandas as pd
df = pd.read_csv(sys.argv[1], dtype=str, keep_default_na=False)
for i in [13,134,420,486,604,821,856]:
    p=df.prompt[i]; j=p.find("{"); s=p[j:]
    try: json.loads(s)
    except Exception as e: print(i, str(e)[:70], "| tail:", repr(s[-80:]))
# near duplicates: word 5-shingle jaccard on symptoms+evidence text
def toks(p):
    return re.findall(r"[a-z0-9]+", p[p.find("{"):].lower())
sh=[set(zip(*[t[k:] for k in range(5)])) for t in map(toks, df.prompt)]
pairs=[]
for a in range(len(sh)):
    for b in range(a+1,len(sh)):
        u=len(sh[a]|sh[b]); 
        if u and len(sh[a]&sh[b])/u>=0.5: pairs.append((a,b,round(len(sh[a]&sh[b])/u,2)))
print("\nnear-dup pairs (5-shingle Jaccard>=0.5):", len(pairs), pairs[:10])
# domain keyword scan
dom={"security":r"\b(attack|malware|phish|brute|intrusion|cve|exfiltrat|ransom|siem|edr|unauthori[sz]ed)","k8s":r"\b(kubernetes|k8s|pod|helm)\b","db":r"\b(postgres|mysql|database|deadlock|replica)","network":r"\b(dns|bgp|tls|certificate|load balancer|latency)","gaming/3d/consumer":r"\b(game|frame|render|gpu|steam|player|photoshop|adobe|sketchfab)"}
for k,pat in dom.items():
    print(f"{k:20s}", df.prompt.str.lower().str.contains(pat,regex=True).sum())
# labels contradicting confidence: count of next_steps, explanation length
ns=collections.Counter()
for v in df.enhanced_completion:
    v=v.strip().removeprefix("```json").removesuffix("```")
    try: ns[len(json.loads(v)["next_steps"])]+=1
    except: pass
print("next_steps count dist:", dict(sorted(ns.items())))
# checklist: are scores ratios? sample
r=df[df.checklist_total_score!=""].iloc[0]
print("score example:", r.checklist_total_score,"/",r.checklist_max_score)
print((df.checklist_total_score==df.checklist_max_score).sum(), "rows where total==max of", (df.checklist_max_score!="").sum())
print("checklist_markdown head:", r.checklist_markdown[:400])
