# Project audit (read-only) - 2026-12-16

Scope: files in this repo only. Nothing was run (the audit shell had no torch/flwr),
so every statement below is about what is saved, not what re-running would give.

## 1. Two result sets exist and are NOT comparable

| | Older artifacts (`artifacts/`) | Flower controlled runs (`f1/runs/`, deck slides 13-15) |
|---|---|---|
| Macro-F1 (FedAvg / quality-aware) | ~0.829 / ~0.830 (3 seeds) | 0.5430 / 0.5261 (3 seeds: 21, 42, 123) |
| Accuracy | ~0.971 | 0.9651 / 0.9638 |
| Training data | client sets totalling ~55.5k rows (`non_iid_client_distribution.csv`) | 5% of each client's real partition (`train-fraction` 0.05), 10 rounds, 1 local epoch |
| Test set | small stratified-looking sample (e.g. 1,500 BENIGN, 294 Bot in `noniid_per_class_comparison.csv`) | fixed first 50,000 rows of `f1/data/test.csv` (natural class mix) |

Most likely reason for the gap (inferred from the files, not proven): the older test
set is far more class-balanced than the natural 50k test subset, so rare classes weigh
more and are easier there; the Flower runs use the natural distribution where several
rare classes are never predicted. Macro-F1 is only meaningful relative to the test set
it was computed on, so do not put the two sets in one table.

Deck check: the mean +- std on slide 13 matches the six controlled runs
(FedAvg mf1 0.5606/0.5061/0.5624, quality-aware 0.5124/0.5037/0.5621).

## 2. Reproducibility gaps
- No script in git creates `f1/data/*.csv` (Dirichlet alpha=0.5, seed 42, 20% client
  validation) - only `partition_metadata.json` records it.
- No script in git creates `artifacts/standard_scaler.joblib`, `label_encoder.joblib`,
  `centralised_mlp.pt` or the old comparison CSVs.
- Not verifiable here: whether the scaler was fitted on training data only. Must be
  confirmed from the original notebook/script (or by refitting on train only).
- `f1/data/` and `f1/runs/live/` are not in git.

## 3. Baseline comparability
`artifacts/centralised_mlp_metrics.json` reports accuracy 0.9725 and weighted-F1 0.969
on 79,310 samples, with no macro-F1 and no per-class values. It is not comparable to the
Flower runs (different test set, no macro-F1). A centralised baseline on the same
50k test subset with the same metrics is still needed.

## 4. Dashboard
- Pages are badged "Saved experiment artifacts": they show the OLDER artifact set
  (macro-F1 ~0.83), not the Flower controlled runs, except the Experiments page which
  also lists saved Flower runs.
- Mock fixtures (`src/data/mockData.js`) are used only when `VITE_USE_MOCK=true`.
- Result: the dashboard and the deck show different headline numbers. Label this
  clearly or switch the dashboard summary to the controlled runs.

## 5. Not implemented vs the project plan
SMOTE / local balancing; centralised baseline on the same test set; heterogeneity
sweep (only alpha=0.5); 2x2 ablation; class-aware aggregation; second dataset;
poisoning robustness; training-time and communication-cost metrics.

## 6. Questions an examiner could ask
- Why 5% of data and 1 local epoch? (scale limit; effect on the conclusion unknown)
- Why does the dashboard show 0.83 while the report shows 0.54?
- Four present classes are never predicted by any model; three classes are absent
  from the 50k test subset.
- Is macro-F1 averaged over classes present in the test subset only? (yes: `f1_label_count`)
