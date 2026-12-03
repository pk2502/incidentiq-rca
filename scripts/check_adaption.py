"""Read-only check of the Adaption account (no training, no dataset changes).
1. Lists AutoScientist runs and their status/fields
2. Lists hosted models the key can call (to find the adapted model's ID)
3. Sends ONE gold-set prompt to the adapted model at temperature 0 (one small inference call)

Usage (key is read from the environment, never from this file):
  set -a; source .env; set +a
  python3 scripts/check_adaption.py [adapted_model_id]
"""
import sys, os, json
import adaption

if not os.environ.get("ADAPTION_API_KEY"):
    sys.exit("ADAPTION_API_KEY is not set. Put it in .env and run: set -a; source .env; set +a")
client = adaption.Adaption()

def short(obj, n=1500):
    d = obj.model_dump() if hasattr(obj, "model_dump") else obj
    return json.dumps(d, default=str, indent=1)[:n]

print("=== 1. AutoScientist runs ===")
runs = list(client.autoscientist.list(limit=20))
for r in runs:
    print(short(r)); print("-" * 60)
if not runs:
    print("(no runs found)")

print("\n=== 2. Hosted models this key can call ===")
models = client.models.list(type="hosted")
d = models.model_dump() if hasattr(models, "model_dump") else models
items = d.get("data", d) if isinstance(d, dict) else d
ids = [m.get("id") for m in items] if isinstance(items, list) else []
print("\n".join(sorted(map(str, ids))) or short(models))
cands = [i for i in ids if i and ("adaption" in str(i) or "qwen3" in str(i).lower())]
print("\nCandidates (adapted / Qwen):", cands)

model_id = sys.argv[1] if len(sys.argv) > 1 else next((i for i in cands if "ffabfe58" in str(i)), None)
print("\n=== 3. One-prompt smoke test ===")
if not model_id:
    print("No adapted model ID found among hosted models; skipping. Re-run with the ID as an argument if you know it.")
    sys.exit(0)
import csv
csv.field_size_limit(10**8)
row = next(csv.DictReader(open("data/gold/gold_test.csv")))
print("Model:", model_id, "| Gold row:", row["incident_id"], "| Expected root_cause:", row["root_cause"])
try:
    resp = client.chat.completions.create(model=model_id, messages=[{"role": "user", "content": row["prompt"]}],
                                          temperature=0, max_tokens=800)
    print(resp.choices[0].message.content[:2000])
except Exception as e:
    print("Call failed:", type(e).__name__, str(e)[:500])
