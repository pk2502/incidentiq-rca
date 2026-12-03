#!/usr/bin/env bash
# Rebuild the whole dataset pipeline from the raw v1 CSV into a temporary folder and check that every
# published file is reproduced byte-for-byte, then re-score the saved Kaggle generations.
# Usage: bash reproduce.sh        (needs: pip install -r requirements.txt; takes about a minute, no GPU)
set -euo pipefail
cd "$(dirname "$0")"
T=$(mktemp -d)
mkdir -p "$T/processed" "$T/augment"
py() { python3 -I "$@" > "$T/log.txt" 2>&1 || { cat "$T/log.txt"; exit 1; }; }

echo "1/8 v1 -> v2 cleaned (taxonomy, repairs)";   py scripts/build_v2.py data/raw/IncidentIQ-RCA-Seed-v1.csv "$T/processed"
echo "2/8 v2 -> v2.1 scoped";                     py scripts/apply_scope.py "$T/processed/IncidentIQ-RCA-v2-cleaned.csv" reports/scope_decisions_v2.csv "$T/processed/IncidentIQ-RCA-v2.1-scoped.csv"
echo "3/8 service-grouped splits (seed 42)";      py scripts/make_splits.py "$T/processed/IncidentIQ-RCA-v2.1-scoped.csv" "$T/splits"
echo "4/8 decoy-evidence examples";               py scripts/augment_distractors.py "$T/splits" data/augment/selection.csv "$T/augment/distractors.csv"
echo "5/8 written abstention/medium examples";    py scripts/augment_written.py "$T/splits" "$T/augment/written_all.csv" data/augment/written_batch*.json
cp data/augment/{label_corrections,row_removals,row_removals_v4,thin_class_rows}.csv "$T/augment/"
echo "6/8 assemble v3 (+ validation suite)";      py scripts/assemble_v3.py "$T/splits" "$T/augment" "$T/v3"
echo "7/8 assemble v4 (+ validation suite)";      py scripts/assemble_v4.py "$T/v3" "$T/augment" "$T/v4"
py scripts/build_gold.py "$T/v4/test.csv" "$T/gold.csv"

fail=0
check() { if cmp -s "$1" "$2"; then echo "   same  $2"; else echo "   DIFF  $2"; fail=1; fi; }
check "$T/processed/IncidentIQ-RCA-v2-cleaned.csv" data/processed/IncidentIQ-RCA-v2-cleaned.csv
check "$T/processed/IncidentIQ-RCA-v2.1-scoped.csv" data/processed/IncidentIQ-RCA-v2.1-scoped.csv
check "$T/augment/distractors.csv" data/augment/distractors.csv
check "$T/augment/written_all.csv" data/augment/written_all.csv
for s in train val test; do
  check "$T/splits/$s.csv" "data/splits/v2.1/$s.csv"
  check "$T/v3/$s.csv" "data/v3/$s.csv"
  check "$T/v4/$s.csv" "data/v4/$s.csv"
  check "$T/v4/$s.train-format.csv" "data/v4/$s.train-format.csv"
done
check "$T/gold.csv" data/gold/gold_test.csv

echo "8/8 re-score saved Kaggle generations"
python3 -I scripts/rescore_kaggle.py eval/kaggle_v1 | tail -1 || fail=1
rm -rf "$T"
[ $fail -eq 0 ] && echo "REPRODUCED: all data files and metrics match." || { echo "Some outputs differ (see above)."; exit 1; }
