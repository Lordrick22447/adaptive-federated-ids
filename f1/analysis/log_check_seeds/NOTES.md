# Site-alone models and the second checker, five seeds

Made by `run_log_check.py` and `analysis/summarize_log_check.py`. Seeds 7, 21, 42, 99 and 123; each
global model is a quality-aware SMOTE run with the same seed. Seeds 21, 42 and 123 use existing runs.
Global runs for 7 and 99 were added with the same settings, chosen before seeing results. All runs completed.
Scores are on the first 50,000 test rows, mean ± standard deviation over seeds.

| Model | Macro-F1 | Attacks caught | False alarms |
|---|---|---|---|
| Global (shared) | 0.6873 ± 0.0054 | 92.22% ± 0.34 | 2.54% ± 0.07 |
| Site 1 alone | 0.4957 ± 0.0082 | 82.66% ± 0.93 | 2.15% ± 0.12 |
| Site 2 alone | 0.6361 ± 0.0189 | 93.39% ± 0.31 | 3.45% ± 0.54 |
| Site 3 alone | 0.7227 ± 0.0124 | 90.29% ± 1.75 | 1.09% ± 0.24 |
| Site 4 alone | 0.6155 ± 0.0082 | 99.00% ± 0.23 | 6.37% ± 0.65 |
| Site 5 alone | 0.5627 ± 0.0169 | 96.96% ± 0.41 | 5.26% ± 0.53 |
| Second checker alone | not measured | 99.25% ± 0.05 | 0.20% ± 0.01 |

## What this shows

- On macro-F1 the global model beat sites 1, 2, 4 and 5 in all five seeds.
- **It lost to Site 3 in all five seeds**, by 0.035 on average. Sharing did not help the largest site here.
- Sites 2, 4 and 5 caught a larger share of attacks than the global model, but with more false alarms.
- Added to the global model, the second check found 92.8% of the attacks it missed. 94.1% of the
  connections it flagged as missed were real attacks, and it doubted 96.3% of the false alarms.
- **The second checker, a federated random forest, beat the global neural network on both attacks
  caught and false alarms in every seed.** It scores attack or normal only here; its naming of attack
  types was not scored.

## Limits

- One partition (alpha 0.5, partition seed 42) and one test set. The spread covers training randomness
  only. Another split could change which site does best.
- Site models train on 5% of their rows for 10 rounds, like the federated runs, without averaging.
- The checker's thresholds were set on validation rows, never on test rows.
- The kind of checker was chosen on validation rows against an isolation forest and an autoencoder.
- Trees can reveal some feature thresholds from a site's data. No privacy analysis was done.
