"""Add domain_scope to v2 from approved decisions. Usage:
python3 -I scripts/apply_scope.py data/processed/IncidentIQ-RCA-v2-cleaned.csv reports/scope_decisions_v2.csv data/processed/IncidentIQ-RCA-v2.1-scoped.csv"""
import sys, hashlib, pandas as pd
src, dec, out = sys.argv[1:4]
df = pd.read_csv(src, dtype=str, keep_default_na=False)
d = pd.read_csv(dec, dtype=str, keep_default_na=False)
assert set(d.your_decision) <= {"in_scope", "off_domain"}
off = set(d.loc[d.your_decision == "off_domain", "incident_id"])
assert off <= set(df.incident_id)
df["domain_scope"] = df.incident_id.map(lambda x: "off_domain" if x in off else "in_scope")
df["eval_eligible"] = (df.domain_scope == "in_scope") & (df.origin != "seed_handwritten")
df.to_csv(out, index=False)
print(df.domain_scope.value_counts().to_dict(), "eval_eligible:", int(df.eval_eligible.sum()))
print("in-scope root_cause:", df[df.domain_scope=="in_scope"].root_cause.value_counts().to_dict())
print("sha256", hashlib.sha256(open(out,"rb").read()).hexdigest())
