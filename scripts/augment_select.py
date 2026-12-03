"""Select source incidents for augmentation (seeded, stratified round-robin over root_cause, disjoint per type).
Usage: python3 -I scripts/augment_select.py data/splits/v2.1 data/augment/selection.csv [seed]"""
import sys, os, json, random
import pandas as pd

splits_dir, out = sys.argv[1], sys.argv[2]
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 42
COUNTS = {"train": {"abstain": 70, "medium": 50, "distractor": 80},
          "val": {"abstain": 10, "medium": 8, "distractor": 10},
          "test": {"abstain": 10, "medium": 8, "distractor": 10}}
rng = random.Random(seed)
rows = []
for split, want in COUNTS.items():
    df = pd.read_csv(f"{splits_dir}/{split}.csv", dtype=str, keep_default_na=False)
    elig = df[(df.root_cause != "insufficient_evidence") & (df.n_evidence.astype(int) >= 3)]
    by_label = {k: list(g.incident_id) for k, g in elig.groupby("root_cause")}
    for v in by_label.values(): rng.shuffle(v)
    used = set()
    for kind in ["abstain", "medium", "distractor"]:
        labels = sorted(by_label); rng.shuffle(labels)
        picked = []
        while len(picked) < want[kind] and any(by_label[l] for l in labels):
            for l in labels:
                while by_label[l] and by_label[l][0] in used: by_label[l].pop(0)
                if by_label[l] and len(picked) < want[kind]:
                    x = by_label[l].pop(0); used.add(x); picked.append((x, l))
        rows += [{"split": split, "aug_type": kind, "source_id": x, "source_root_cause": l} for x, l in picked]
os.makedirs(os.path.dirname(out), exist_ok=True)
sel = pd.DataFrame(rows)
sel.to_csv(out, index=False)
print(sel.groupby(["split", "aug_type"]).size().to_string())
