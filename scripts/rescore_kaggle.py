"""Re-score the saved Kaggle generations offline (no GPU) and check them against the published results.

Usage: python3 -I scripts/rescore_kaggle.py [eval/kaggle_v1]
Reads data/v4/test.csv, data/augment/distractor_ids_eval.csv and <run>/raw_outputs_{base,adapted}.jsonl,
re-computes every metric with scripts/score_eval.py, and compares against <run>/results.json.
Exits non-zero if any test-set metric or bootstrap interval differs.
"""
import json
import math
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_eval import majority_outputs, paired_bootstrap, score  # noqa: E402

run = sys.argv[1] if len(sys.argv) > 1 else "eval/kaggle_v1"
test = pd.read_csv("data/v4/test.csv", dtype=str, keep_default_na=False)
dist = pd.read_csv("data/augment/distractor_ids_eval.csv", dtype=str, keep_default_na=False)
distractor_ids = {r.incident_id: set(r.distractor_ids.split(",")) for r in dist.itertuples()}
published = json.load(open(os.path.join(run, "results.json")))


def load(tag):
    with open(os.path.join(run, f"raw_outputs_{tag}.jsonl")) as f:
        return {o["incident_id"]: o["output"] for o in map(json.loads, f)}


outputs = {"majority": majority_outputs(test), "base": load("base"), "adapted": load("adapted")}
per_row, bad = {}, 0
print(f"{'metric':32} {'majority':>9} {'base':>9} {'adapted':>9}")
results = {}
for name, out in outputs.items():
    results[name], per_row[name] = score(test, out, distractor_ids)
for key, val in results["adapted"].items():
    if not isinstance(val, (int, float)):
        continue
    print(f"{key:32}" + "".join(f" {results[m][key]:9.3f}" for m in outputs))
    for m in outputs:
        ref = published[f"test/{m}"][key]
        if not math.isclose(results[m][key], ref, abs_tol=1e-9):
            print(f"  MISMATCH test/{m}/{key}: recomputed {results[m][key]} vs published {ref}")
            bad += 1

boot = paired_bootstrap(per_row["base"], per_row["adapted"])  # returns adapted minus base
for key in ("accuracy_delta_ci95", "macro_f1_delta_ci95"):
    ref = published["bootstrap"]["test"][key]
    same = all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(boot[key], ref))
    print(f"bootstrap {key}: {[round(x, 3) for x in boot[key]]} {'(matches)' if same else f'MISMATCH vs {ref}'}")
    bad += 0 if same else 1

print("ALL METRICS MATCH results.json" if not bad else f"{bad} mismatches")
sys.exit(1 if bad else 0)
