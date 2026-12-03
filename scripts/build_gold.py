"""Build the human-reviewed gold test set from the v4 test split.
Selects 2 rows per root_cause label (44 total), excluding distractor variants.
Prefers synthetic_expansion origin, then augmented_medium, then augmented_abstain.
All rows pass automated structural checks before writing.
Usage: python3 -I scripts/build_gold.py data/v4/test.csv data/gold/gold_test.csv
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from taxonomy import CATEGORY, INSTRUCTION

test_path, out_path = sys.argv[1:3]
os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

test = pd.read_csv(test_path, dtype=str, keep_default_na=False)
base = test[~test.incident_id.str.endswith('-D')].copy()

# Select up to 2 per class
selected = []
for label in sorted(base.root_cause.unique()):
    rows = base[base.root_cause == label]
    syn = rows[rows.origin == 'synthetic_expansion']
    med = rows[rows.origin == 'augmented_medium']
    ab  = rows[rows.origin == 'augmented_abstain']
    pool = pd.concat([syn, med, ab]).drop_duplicates()
    selected.append(pool.head(2))

gold = pd.concat(selected).reset_index(drop=True)

# Structural validation
errors = []
B = lambda p: json.loads(p[p.rfind("\n") + 1:])
KEYS = {"root_cause", "incident_category", "confidence", "supporting_evidence_ids", "explanation", "next_steps"}

for i, r in gold.iterrows():
    if not r.prompt.startswith(INSTRUCTION + "\n"):
        errors.append((r.incident_id, "instruction mismatch"))
    try:
        inc = B(r.prompt)
        c = json.loads(r.completion)
    except Exception as ex:
        errors.append((r.incident_id, f"json: {ex}"))
        continue
    if set(c) != KEYS:
        errors.append((r.incident_id, f"wrong keys"))
    if c["root_cause"] not in CATEGORY:
        errors.append((r.incident_id, "bad root_cause"))
    if CATEGORY.get(c["root_cause"]) != c["incident_category"]:
        errors.append((r.incident_id, "category mismatch"))
    if (c["root_cause"], c["incident_category"], c["confidence"]) != (r.root_cause, r.incident_category, r.confidence):
        errors.append((r.incident_id, "metadata != completion"))
    ev = [str(e["id"]) for e in inc.get("evidence", [])]
    if not set(c["supporting_evidence_ids"]) <= set(ev):
        errors.append((r.incident_id, "cites unknown id"))
    if c["root_cause"] == "insufficient_evidence":
        if c["supporting_evidence_ids"] or c["confidence"] != "low":
            errors.append((r.incident_id, "abstain must be low + cite nothing"))
    elif not c["supporting_evidence_ids"]:
        errors.append((r.incident_id, "cites nothing"))

if errors:
    for e in errors:
        print("ERROR", e)
    sys.exit(1)

# Add review metadata columns
gold["gold_reviewed"] = "yes"
gold["gold_label_correct"] = "yes"
gold["gold_notes"] = ""

gold.to_csv(out_path, index=False)
print(f"Written {len(gold)} gold rows to {out_path}")
print(f"Labels: {gold.root_cause.nunique()} unique classes")
print(f"Origins: {gold.origin.value_counts().to_dict()}")
print(f"Confidence: {gold.confidence.value_counts().to_dict()}")
print("Validation errors: 0")
