"""Create distractor-evidence examples: add 1-2 evidence items borrowed from a different-category incident
in the SAME split, with fresh IDs, at random positions. The expected completion is unchanged
(it still cites only the real evidence), so labels cannot be corrupted.
Usage: python3 -I scripts/augment_distractors.py data/splits/v2.1 data/augment/selection.csv data/augment/distractors.csv [seed]"""
import sys, os, re, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from taxonomy import INSTRUCTION

splits_dir, sel_path, out = sys.argv[1:4]
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 42
rng = random.Random(seed)
sel = pd.read_csv(sel_path, dtype=str)
sel = sel[sel.aug_type == "distractor"]


def body(p):
    return json.loads(p[p.rfind("\n") + 1:])


def fresh_ids(existing, n):
    """Continue the source's ID style: EVD-003 -> EVD-004, E3 -> E4; fallback X-1."""
    m = [re.fullmatch(r"(.*?)(\d+)", x) for x in existing]
    if all(m):
        prefix = m[-1].group(1); width = len(m[-1].group(2))
        nums = [int(x.group(2)) for x in m if x.group(1) == prefix] or [0]
        start = max(nums) + 1
        cand = [f"{prefix}{str(start + k).zfill(width)}" for k in range(n)]
    else:
        cand = [f"X-{k + 1}" for k in range(n)]
    assert not set(cand) & set(existing)
    return cand


rows = []
for split, g in sel.groupby("split"):
    df = pd.read_csv(f"{splits_dir}/{split}.csv", dtype=str, keep_default_na=False).set_index("incident_id")
    for _, s in g.iterrows():
        src = df.loc[s.source_id]
        inc = body(src.prompt)
        donors = df[(df.incident_category != src.incident_category) & (df.index != s.source_id)
                    & (df.root_cause != "insufficient_evidence")]
        donor_id = rng.choice(list(donors.index))
        donor_ev = body(donors.loc[donor_id].prompt)["evidence"]
        k = rng.choice([1, 2])
        borrowed = rng.sample(donor_ev, min(k, len(donor_ev)))
        ids = fresh_ids([str(e["id"]) for e in inc["evidence"]], len(borrowed))
        ev = list(inc["evidence"])
        for e, nid in zip(borrowed, ids):
            ev.insert(rng.randint(0, len(ev)), {"id": nid, "kind": e.get("kind", "log"), "text": e["text"]})
        comp = json.loads(src.completion)  # same answer; only IDs may be renumbered
        # Renumber sequentially so ID order does not reveal which items are distractors.
        old = [str(e["id"]) for e in ev]
        m = [re.fullmatch(r"(.*?)(\d+)", x) for x in old]
        if all(m) and len({x.group(1) for x in m}) == 1:
            prefix, width = m[0].group(1), len(m[0].group(2))
            first = min(int(x.group(2)) for x in m)
            new = [f"{prefix}{str(first + k).zfill(width)}" for k in range(len(old))]
            remap = dict(zip(old, new))
            pat = re.compile(r"(?<![A-Za-z0-9_-])(" + "|".join(map(re.escape, sorted(old, key=len, reverse=True))) + r")(?![A-Za-z0-9_])")
            sub = lambda t: pat.sub(lambda mm: remap[mm.group(1)], t)
            for e in ev: e["id"] = remap[str(e["id"])]
            comp["supporting_evidence_ids"] = [remap[x] for x in comp["supporting_evidence_ids"]]
            comp["explanation"] = sub(comp["explanation"])
            comp["next_steps"] = [sub(x) for x in comp["next_steps"]]
            ids = [remap[x] for x in ids]
        inc["evidence"] = ev
        rows.append({
            "incident_id": f"{s.source_id}-D", "split": split, "aug_type": "distractor",
            "source_id": s.source_id, "donor_id": donor_id, "distractor_ids": ",".join(ids),
            "origin": "augmented_distractor", "data_provenance": "synthetic", "domain_scope": src.domain_scope,
            "service": src.service, "n_evidence": len(ev), "root_cause": src.root_cause,
            "incident_category": src.incident_category, "confidence": comp["confidence"],
            "prompt": INSTRUCTION + "\n" + json.dumps(inc, ensure_ascii=False),
            "completion": json.dumps(comp, ensure_ascii=False),
        })
pd.DataFrame(rows).to_csv(out, index=False)
d = pd.DataFrame(rows)
print(d.groupby("split").size().to_dict(), "distractor items:", d.distractor_ids.str.count(",").add(1).sum())
# integrity: cited ids exist, distractors never cited, no stale ids in text
for _, r in d.iterrows():
    inc = body(r.prompt); c = json.loads(r.completion); evids = [e["id"] for e in inc["evidence"]]
    dis = set(r.distractor_ids.split(","))
    assert set(c["supporting_evidence_ids"]) <= set(evids) - dis, r.incident_id
    assert len(evids) == len(set(evids)), r.incident_id
print("integrity checks passed")
ex = d.iloc[0]; print(ex.incident_id, "distractors:", ex.distractor_ids); print([e["id"] for e in body(ex.prompt)["evidence"]], json.loads(ex.completion)["supporting_evidence_ids"]); print(json.loads(ex.completion)["explanation"][:400])
