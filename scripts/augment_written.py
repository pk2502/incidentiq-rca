"""Build hand-written abstention / medium-confidence examples from spec JSON files.
Each spec: split, aug_type (abstain|medium), source_id, keep [evidence ids, original numbering],
optional recent_changes / symptoms overrides, supporting, explanation, next_steps (text uses ORIGINAL ids).
Evidence is renumbered sequentially so gaps never reveal removed items; text references are remapped.
Usage: python3 -I scripts/augment_written.py data/splits/v2.1 data/augment/written.csv spec1.json [spec2.json ...]"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from taxonomy import INSTRUCTION, CATEGORY

splits_dir, out, *specs = sys.argv[1:]
items = [x for p in specs for x in json.load(open(p))]
cache, rows, errors = {}, [], []


def idpat(ids):
    return re.compile(r"(?<![A-Za-z0-9_-])(" + "|".join(map(re.escape, sorted(ids, key=len, reverse=True))) + r")(?![A-Za-z0-9_])")


seen = set()
for s in items:
    key = (s["source_id"], s["aug_type"])
    if key in seen: errors.append((key, "duplicate spec")); continue
    seen.add(key)
    split = s["split"]
    if split not in cache:
        cache[split] = pd.read_csv(f"{splits_dir}/{split}.csv", dtype=str, keep_default_na=False).set_index("incident_id")
    src = cache[split].loc[s["source_id"]]
    inc = json.loads(src.prompt[src.prompt.rfind("\n") + 1:])
    all_ids = [str(e["id"]) for e in inc["evidence"]]
    tag = f'{s["source_id"]}/{s["aug_type"]}'

    # ---- checks on spec (original id space) ----
    if not set(s["keep"]) <= set(all_ids): errors.append((tag, f"keep ids not in source: {set(s['keep']) - set(all_ids)}"))
    if not set(s["supporting"]) <= set(s["keep"]): errors.append((tag, "supporting not subset of keep"))
    removed = [x for x in all_ids if x not in s["keep"]]
    text = s["explanation"] + " " + " ".join(s["next_steps"])
    if removed and idpat(removed).search(text): errors.append((tag, f"text mentions removed id: {idpat(removed).findall(text)}"))
    if s["aug_type"] == "abstain":
        if s["supporting"]: errors.append((tag, "abstain must cite nothing"))
        root, conf = "insufficient_evidence", "low"
    elif s["aug_type"] == "medium":
        if not s["supporting"]: errors.append((tag, "medium must cite evidence"))
        if not removed: errors.append((tag, "medium must remove at least one item"))
        root, conf = src.root_cause, "medium"
    else:
        errors.append((tag, "bad aug_type")); continue
    if len(s["next_steps"]) < 2 or len(s["explanation"]) < 150: errors.append((tag, "too short"))

    # ---- build ----
    ev = [dict(e) for e in inc["evidence"] if str(e["id"]) in s["keep"]]
    exp, steps, sup = s["explanation"], list(s["next_steps"]), list(s["supporting"])
    kept = [str(e["id"]) for e in ev]
    m = [re.fullmatch(r"(.*?)(\d+)", x) for x in all_ids]
    if kept and all(m) and len({x.group(1) for x in m}) == 1:
        prefix, width = m[0].group(1), len(m[0].group(2))
        first = min(int(x.group(2)) for x in m)
        remap = {o: f"{prefix}{str(first + k).zfill(width)}" for k, o in enumerate(kept)}
        pat = idpat(kept)
        sub = lambda t: pat.sub(lambda mm: remap[mm.group(1)], t)
        for e in ev: e["id"] = remap[str(e["id"])]
        exp, steps, sup = sub(exp), [sub(x) for x in steps], [remap[x] for x in sup]
    inc["evidence"] = ev
    if "recent_changes" in s: inc["recent_changes"] = s["recent_changes"]
    if "symptoms" in s: inc["symptoms"] = s["symptoms"]
    comp = {"root_cause": root, "incident_category": CATEGORY[root], "confidence": conf,
            "supporting_evidence_ids": sup, "explanation": exp, "next_steps": steps}
    rows.append({
        "incident_id": f'{s["source_id"]}-{"A" if s["aug_type"] == "abstain" else "M"}', "split": split,
        "aug_type": s["aug_type"], "source_id": s["source_id"], "origin": f'augmented_{s["aug_type"]}',
        "data_provenance": "synthetic", "domain_scope": src.domain_scope, "service": src.service,
        "n_evidence": len(ev), "root_cause": root, "incident_category": CATEGORY[root], "confidence": conf,
        "prompt": INSTRUCTION + "\n" + json.dumps(inc, ensure_ascii=False),
        "completion": json.dumps(comp, ensure_ascii=False),
    })

if errors:
    for e in errors: print("ERROR", e)
    sys.exit(1)
d = pd.DataFrame(rows)
assert d.prompt.is_unique
d.to_csv(out, index=False)
print("built", len(d), d.groupby(["split", "aug_type"]).size().to_dict())
