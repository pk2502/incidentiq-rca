"""Flag off-domain (gaming/graphics/consumer-device) incidents for review. Read-only.
Usage: python3 -I scripts/flag_scope.py data/processed/IncidentIQ-RCA-v2-cleaned.csv reports/scope_review_v2.csv"""
import sys, json, re
import pandas as pd
OFF = {
  "gaming": r"\b(game|gaming|gamer|player|players|anti[- ]?cheat|matchmaking|leaderboard|steam|xbox|playstation|console|esports|multiplayer|loot|lobby|save ?file|savegame)\b",
  "graphics_media": r"\b(frame ?rate|fps|frame pacing|render(ing|er)?|shader|texture|mesh|gpu driver|graphics driver|directx|vulkan|opengl|sketchfab|blender|3d model|codec|video playback|photoshop|adobe)\b",
  "consumer_device": r"\b(laptop|battery|fan control|asus|bios|bluetooth|usb|printer|webcam|smartphone|headset|wearable|smart ?watch|drone|desktop pc|home router|thermostat|keyboard|mouse|touchpad|display panel|monitor brightness)\b",
}
# signals that the incident is still squarely ops/IT even if a keyword hits
ON = r"\b(kubernetes|k8s|pod|cluster|api|gateway|database|postgres|mysql|redis|kafka|load balancer|cdn|dns|tls|certificate|iam|siem|waf|server|backend|microservice|deployment|ci/cd|pipeline|cloud|aws|azure|gcp|s3|nginx|queue)\b"
def T(x):
    return " ".join(map(T, x)) if isinstance(x, list) else (json.dumps(x) if isinstance(x, dict) else str(x))
df = pd.read_csv(sys.argv[1], dtype=str, keep_default_na=False)
rows = []
for _, r in df.iterrows():
    inc = json.loads(r.prompt[r.prompt.rfind("\n")+1:])
    txt = " ".join([T(inc.get("service","")), T(inc.get("symptoms","")), T(inc.get("recent_changes",""))] + [T(e.get("text","")) for e in inc.get("evidence",[])]).lower()
    head = (T(inc.get("service","")) + " " + T(inc.get("symptoms",""))).lower()
    hits = {k: sorted(set(m.group(0) for m in re.finditer(p, txt))) for k, p in OFF.items()}
    hits = {k: v for k, v in hits.items() if v}
    if not hits: continue
    n_off = sum(len(v) for v in hits.values())
    head_hit = any(re.search(p, head) for p in OFF.values())
    on = sorted(set(m.group(0) for m in re.finditer(ON, txt)))
    # proposal: off_domain if the service/symptoms themselves are off-domain and ops signals are weak
    if head_hit and (n_off >= 2 or len(on) <= 1):
        prop = "off_domain"
    elif head_hit or n_off >= 2:
        prop = "borderline"
    else:
        continue  # single incidental keyword in evidence only -> in scope
    rows.append({"incident_id": r.incident_id, "proposed_scope": prop, "service": T(inc.get("service","")),
                 "symptoms": T(inc.get("symptoms",""))[:220], "off_domain_hits": "; ".join(f"{k}:{','.join(v)}" for k,v in hits.items()),
                 "ops_signals": ",".join(on[:6]), "root_cause": r.root_cause, "your_decision": ""})
out = pd.DataFrame(rows).sort_values(["proposed_scope","incident_id"], ascending=[False, True])
out.to_csv(sys.argv[2], index=False)
print(out.proposed_scope.value_counts().to_dict())
print(out[out.proposed_scope=="off_domain"].root_cause.value_counts().head(8).to_dict())
for p in ["off_domain","borderline"]:
    print(f"\n--- sample {p} ---")
    for _, x in out[out.proposed_scope==p].sample(8, random_state=1).iterrows():
        print(f"{x.incident_id} | {x.service[:45]} | {x.off_domain_hits[:70]} | ops:{x.ops_signals[:40]}")
