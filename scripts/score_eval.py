"""Scoring for IncidentIQ-RCA model outputs (shared by the Kaggle notebook and local runs).

score(test_df, outputs, distractor_ids) -> (metrics: dict, per_row: DataFrame)
  test_df:        rows with incident_id, prompt, completion, root_cause, incident_category, confidence
  outputs:        {incident_id: raw generated text}
  distractor_ids: {incident_id: set of distractor evidence IDs} for -D rows

Rules (see EVALUATION.md): outputs that fail to parse or violate the schema are wrong on
every metric; nothing is dropped. Abstention = root_cause "insufficient_evidence".
"""
import json, re, random
import pandas as pd

CATEGORY = {"insufficient_evidence": "abstain", "configuration_error": "configuration", "deployment_regression": "change_management", "dependency_version_incompatibility": "change_management", "software_bug": "application", "concurrency_race_condition": "application", "memory_exhaustion": "infrastructure", "disk_storage_exhaustion": "infrastructure", "storage_io_failure": "infrastructure", "capacity_resource_exhaustion": "infrastructure", "hardware_firmware_failure": "infrastructure", "database_performance": "data_store", "database_connection_exhaustion": "data_store", "data_migration_schema_error": "data_store", "cache_failure": "data_store", "network_connectivity": "network", "dns_error": "network", "certificate_tls_error": "network", "time_sync_error": "network", "auth_credential_error": "security", "security_policy_misconfiguration": "security", "third_party_dependency_failure": "external", "ml_model_data_issue": "ml_system"}
LABELS = sorted(CATEGORY)
CATS = sorted(set(CATEGORY.values()))
KEYS = {"root_cause", "incident_category", "confidence", "supporting_evidence_ids", "explanation", "next_steps"}
ABSTAIN = "insufficient_evidence"
INVALID = "__invalid__"


def parse_output(text):
    """Return (obj or None, strict_json: bool). Strips think blocks and code fences; lenient fallback to first {...}."""
    if text is None:
        return None, False
    t = re.sub(r"<think>.*?</think>", "", str(text), flags=re.S).strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t).strip()
    try:
        return json.loads(t), True
    except Exception:
        m = re.search(r"\{.*\}", t, re.S)
        if m:
            try:
                return json.loads(m.group()), False
            except Exception:
                pass
    return None, False


def schema_ok(o):
    return (isinstance(o, dict) and set(o) == KEYS and o.get("root_cause") in CATEGORY
            and o.get("incident_category") in CATS and o.get("confidence") in {"high", "medium", "low"}
            and isinstance(o.get("supporting_evidence_ids"), list) and isinstance(o.get("next_steps"), list)
            and isinstance(o.get("explanation"), str))


def _prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def macro_f1(gold, pred, labels):
    fs = []
    for L in labels:
        tp = sum(g == L and p == L for g, p in zip(gold, pred))
        fp = sum(g != L and p == L for g, p in zip(gold, pred))
        fn = sum(g == L and p != L for g, p in zip(gold, pred))
        fs.append(_prf(tp, fp, fn)[2])
    return sum(fs) / len(fs) if fs else 0.0


def score(test_df, outputs, distractor_ids=None):
    distractor_ids = distractor_ids or {}
    rows = []
    for _, r in test_df.iterrows():
        inc = json.loads(r.prompt[r.prompt.rfind("\n") + 1:])
        gold = json.loads(r.completion)
        ev = {str(e["id"]) for e in inc.get("evidence", [])}
        obj, strict = parse_output(outputs.get(r.incident_id))
        valid = schema_ok(obj)
        pred_rc = obj["root_cause"] if valid else INVALID
        pred_cat = obj["incident_category"] if valid else INVALID
        pred_conf = obj["confidence"] if valid else INVALID
        cited = {str(x) for x in obj["supporting_evidence_ids"]} if valid else set()
        gold_cited = {str(x) for x in gold["supporting_evidence_ids"]}
        dis = distractor_ids.get(r.incident_id, set())
        rows.append({
            "incident_id": r.incident_id, "gold_root_cause": gold["root_cause"], "pred_root_cause": pred_rc,
            "gold_category": gold["incident_category"], "pred_category": pred_cat,
            "gold_confidence": gold["confidence"], "pred_confidence": pred_conf,
            "strict_json": strict, "schema_valid": valid,
            "rc_correct": pred_rc == gold["root_cause"], "cat_correct": pred_cat == gold["incident_category"],
            "ev_tp": len(cited & gold_cited), "ev_fp": len(cited - gold_cited), "ev_fn": len(gold_cited - cited),
            "hallucinated_citation": bool(cited - ev), "is_distractor_row": bool(dis),
            "cited_distractor": bool(cited & dis),
        })
    d = pd.DataFrame(rows)
    n = len(d)
    gold_rc, pred_rc = list(d.gold_root_cause), list(d.pred_root_cause)
    labels_present = sorted(set(gold_rc))
    ab_tp = int(((d.gold_root_cause == ABSTAIN) & (d.pred_root_cause == ABSTAIN)).sum())
    ab_fp = int(((d.gold_root_cause != ABSTAIN) & (d.pred_root_cause == ABSTAIN)).sum())
    ab_fn = int(((d.gold_root_cause == ABSTAIN) & (d.pred_root_cause != ABSTAIN)).sum())
    ab_p, ab_r, ab_f = _prf(ab_tp, ab_fp, ab_fn)
    ev_p, ev_r, ev_f = _prf(int(d.ev_tp.sum()), int(d.ev_fp.sum()), int(d.ev_fn.sum()))
    uncertain = d[d.gold_confidence.isin(["low", "medium"])]
    dis_rows = d[d.is_distractor_row]
    valid = d[d.schema_valid]
    m = {
        "n_rows": n,
        "strict_json_rate": d.strict_json.mean(),
        "schema_valid_rate": d.schema_valid.mean(),
        "root_cause_accuracy": d.rc_correct.mean(),
        "root_cause_macro_f1": macro_f1(gold_rc, pred_rc, labels_present),
        "category_accuracy": d.cat_correct.mean(),
        "category_macro_f1": macro_f1(list(d.gold_category), list(d.pred_category), sorted(set(d.gold_category))),
        "abstention_precision": ab_p, "abstention_recall": ab_r, "abstention_f1": ab_f,
        "abstention_counts": {"gold": int((d.gold_root_cause == ABSTAIN).sum()), "predicted": ab_tp + ab_fp, "correct": ab_tp},
        "overconfidence_rate": (uncertain.pred_confidence == "high").mean() if len(uncertain) else float("nan"),
        "confidence_accuracy": (d.gold_confidence == d.pred_confidence).mean(),
        "evidence_precision": ev_p, "evidence_recall": ev_r, "evidence_f1": ev_f,
        "hallucinated_citation_rate": valid.hallucinated_citation.mean() if len(valid) else float("nan"),
        "distractor_citation_rate": dis_rows.cited_distractor.mean() if len(dis_rows) else float("nan"),
        "n_distractor_rows": len(dis_rows),
    }
    return m, d


def per_label(d):
    out = []
    for L in sorted(set(d.gold_root_cause)):
        tp = int(((d.gold_root_cause == L) & (d.pred_root_cause == L)).sum())
        fp = int(((d.gold_root_cause != L) & (d.pred_root_cause == L)).sum())
        fn = int(((d.gold_root_cause == L) & (d.pred_root_cause != L)).sum())
        p, r, f = _prf(tp, fp, fn)
        out.append({"label": L, "support": tp + fn, "precision": p, "recall": r, "f1": f, "noisy_small_support": tp + fn < 3})
    return pd.DataFrame(out)


def paired_bootstrap(d_a, d_b, n_boot=2000, seed=42):
    """95% CI for (B - A) in root-cause accuracy and macro-F1, resampling rows jointly."""
    assert list(d_a.incident_id) == list(d_b.incident_id)
    rng = random.Random(seed)
    n = len(d_a)
    acc, mf = [], []
    ga, pa, pb = list(d_a.gold_root_cause), list(d_a.pred_root_cause), list(d_b.pred_root_cause)
    ca, cb = list(d_a.rc_correct), list(d_b.rc_correct)
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        acc.append(sum(cb[i] for i in idx) / n - sum(ca[i] for i in idx) / n)
        g = [ga[i] for i in idx]; labs = sorted(set(g))
        mf.append(macro_f1(g, [pb[i] for i in idx], labs) - macro_f1(g, [pa[i] for i in idx], labs))
    q = lambda xs: (sorted(xs)[int(0.025 * len(xs))], sorted(xs)[int(0.975 * len(xs)) - 1])
    return {"accuracy_delta_ci95": q(acc), "macro_f1_delta_ci95": q(mf),
            "p_accuracy_delta_le_0": sum(x <= 0 for x in acc) / len(acc)}


def majority_outputs(test_df):
    o = {"root_cause": "configuration_error", "incident_category": "configuration", "confidence": "high",
         "supporting_evidence_ids": [], "explanation": "majority-class baseline", "next_steps": ["n/a", "n/a"]}
    return {i: json.dumps(o) for i in test_df.incident_id}
