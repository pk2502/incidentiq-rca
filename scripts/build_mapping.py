import sys, json, collections, csv
sys.path.insert(0, "scripts")
import pandas as pd
from taxonomy import map_label, CATEGORY, slug
df = pd.read_csv(sys.argv[1], dtype=str, keep_default_na=False)
c = collections.Counter()
for v in df.enhanced_completion:
    v = v.strip().removeprefix("```json").removesuffix("```")
    c[json.loads(v)["root_cause"]] += 1
rows, unmapped = [], []
for lab, n in sorted(c.items(), key=lambda x: (-x[1], x[0])):
    try:
        canon, rule = map_label(lab)
        rows.append((lab, n, canon, CATEGORY[canon], rule))
    except KeyError:
        unmapped.append(lab)
print("unmapped:", unmapped)
with open("reports/root_cause_mapping_v1.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["original_label","rows","canonical_label","category","matched_rule"]); w.writerows(rows)
tot = collections.Counter(); cat = collections.Counter(); nlab = collections.Counter()
for lab, n, canon, ct, _ in rows:
    tot[canon] += n; cat[ct] += n; nlab[canon] += 1
for k, n in tot.most_common(): print(f"{k:36s} {n:4d} rows  {nlab[k]:3d} labels  [{CATEGORY[k]}]")
print(); print(dict(cat.most_common()))
