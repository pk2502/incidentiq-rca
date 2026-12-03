"""Build IncidentIQ-RCA-v2-cleaned from v1 (original is never modified).
Usage: python3 -I scripts/build_v2.py data/raw/IncidentIQ-RCA-Seed-v1.csv data/processed
"""
import sys, os, json, hashlib, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from taxonomy import map_label, CATEGORY, INSTRUCTION

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
LABELS = sorted(CATEGORY)  # 23 canonical labels incl. insufficient_evidence
CONF = {"high", "medium", "low"}


log = collections.defaultdict(list)


def repair_json(s: str, row: int, max_iter: int = 30):
    """Escape the exact offending char reported by the parser, repeat until it parses."""
    for _ in range(max_iter):
        try:
            return json.loads(s)
        except json.JSONDecodeError as e:
            if e.msg.startswith("Invalid \\escape"):
                s = s[:e.pos] + "\\" + s[e.pos:]
                log["prompt_repairs"].append((row, "escaped backslash", e.pos))
            elif e.msg.startswith("Expecting ',' delimiter") or e.msg.startswith("Expecting ':' delimiter"):
                q = s.rfind('"', 0, e.pos)
                s = s[:q] + '\\"' + s[q + 1:]
                log["prompt_repairs"].append((row, "escaped inner quote", q))
            else:
                raise
    raise ValueError(f"row {row}: could not repair prompt JSON")


def split_prompt(p: str, row: int):
    i = p.find("{")
    body = p[i:]
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return repair_json(body, row)


def parse_completion(s: str, row: int):
    t = s.strip()
    if t.startswith("```"):
        t = t.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        log["fence_stripped"].append(row)
    return json.loads(t)


df = pd.read_csv(SRC, dtype=str, keep_default_na=False)
src_sha = hashlib.sha256(open(SRC, "rb").read()).hexdigest()
out_rows, errors = [], []

for i, r in df.iterrows():
    inc = split_prompt(r.prompt, i)
    comp = parse_completion(r.enhanced_completion, i)
    orig_label = comp["root_cause"]
    canon, _ = map_label(orig_label)
    cat = CATEGORY[canon]
    ev_ids = [str(e["id"]) for e in inc.get("evidence", [])]

    new_comp = {
        "root_cause": canon,
        "incident_category": cat,
        "confidence": str(comp["confidence"]).lower(),
        "supporting_evidence_ids": [str(x) for x in comp["supporting_evidence_ids"]],
        "explanation": comp["explanation"].strip(),
        "next_steps": [s.strip() for s in comp["next_steps"]],
    }
    if canon == "insufficient_evidence" and new_comp["confidence"] != "low":
        log["abstain_confidence_forced_low"].append((i, new_comp["confidence"]))
        new_comp["confidence"] = "low"
    prompt = INSTRUCTION + "\n" + json.dumps(inc, ensure_ascii=False)

    # --- validation (hard fail collects errors) ---
    if new_comp["confidence"] not in CONF: errors.append((i, "bad confidence"))
    if not set(new_comp["supporting_evidence_ids"]) <= set(ev_ids): errors.append((i, "cites unknown evidence id"))
    if canon != "insufficient_evidence" and not new_comp["supporting_evidence_ids"]: errors.append((i, "non-abstain with no evidence"))
    if not new_comp["explanation"] or not new_comp["next_steps"]: errors.append((i, "empty explanation/next_steps"))
    if len(set(ev_ids)) != len(ev_ids): errors.append((i, "duplicate evidence ids in prompt"))

    seed = r.expand_row_source == ""
    out_rows.append({
        "incident_id": f"IIQ-{i+1:04d}",
        "v1_row": i,
        "v1_incident_id": r.incident_id,
        "origin": "seed_handwritten" if seed else "synthetic_expansion",
        "data_provenance": "synthetic",
        "service": inc.get("service", ""),
        "n_evidence": len(ev_ids),
        "root_cause": canon,
        "root_cause_original": orig_label,
        "incident_category": cat,
        "confidence": new_comp["confidence"],
        "cites_all_evidence": set(new_comp["supporting_evidence_ids"]) == set(ev_ids),
        "v1_checklist_score": r.checklist_total_score,
        "v1_checklist_max": r.checklist_max_score,
        "prompt": prompt,
        "completion": json.dumps(new_comp, ensure_ascii=False),
    })

out = pd.DataFrame(out_rows)
assert out.prompt.is_unique, "duplicate prompts after rebuild"

# Round-trip check: every prompt body and completion must parse again
for _, r in out.iterrows():
    json.loads(r.prompt[r.prompt.find("{", len(INSTRUCTION)):])
    json.loads(r.completion)

path = os.path.join(OUT, "IncidentIQ-RCA-v2-cleaned.csv")
out.to_csv(path, index=False)
# platform-ready 2-column file (prompt/completion) for Adaptive Data / AutoScientist
out[["prompt", "completion"]].to_csv(os.path.join(OUT, "IncidentIQ-RCA-v2-cleaned.train-format.csv"), index=False)

stats = {
    "source_file": os.path.basename(SRC), "source_sha256": src_sha,
    "rows": len(out), "validation_errors": errors,
    "fence_stripped_rows": log["fence_stripped"],
    "prompt_repairs": log["prompt_repairs"],
    "abstain_confidence_forced_low": log["abstain_confidence_forced_low"],
    "repaired_prompt_rows": sorted({x[0] for x in log["prompt_repairs"]}),
    "root_cause_counts": out.root_cause.value_counts().to_dict(),
    "category_counts": out.incident_category.value_counts().to_dict(),
    "confidence_counts": out.confidence.value_counts().to_dict(),
    "cites_all_evidence": int(out.cites_all_evidence.sum()),
    "origin_counts": out.origin.value_counts().to_dict(),
    "output_sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
    "instruction": INSTRUCTION,
}
json.dump(stats, open(os.path.join(OUT, "v2_build_stats.json"), "w"), indent=2, default=str)
print(json.dumps({k: v for k, v in stats.items() if k not in ("root_cause_counts", "instruction")}, indent=1, default=str))
