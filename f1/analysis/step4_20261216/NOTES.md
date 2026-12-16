# Step 4 notes: heterogeneity sweep and balancing ablation

Plain-language reading of `summary.csv`, which `f1/analysis/summarize_step4.py` builds from saved
run folders. Per-class precision, recall and prediction counts come from the same runs'
`test_per_class_final.csv`. Differences are computed from unrounded values.

## Main findings

1. **Quality-aware vs FedAvg: null result.** No setting shows a useful gain for quality-aware.
2. **SMOTE gives the largest gain.** Macro-F1 rises from about 0.54 to 0.69 at alpha 0.5.
3. **SMOTE + class weights is a negative result.** It is about 0.10 macro-F1 worse than SMOTE alone.
4. **Strong heterogeneity hurts.** Alpha 0.1 is far below alpha 0.5. Differences among alpha 0.5,
   1.0 and 10 are small or inconsistent.

## What was held constant

- Seeds 21, 42 and 123; 5 clients; 10 rounds; 1 local epoch; learning rate 0.001; batch size 256.
- 5% of each client's training partition (about 90,494 real rows in total) and 1,000 validation rows
  per client.
- The first 50,000 rows of `f1/data/test.csv`, and the saved scaler in `artifacts/`.
- Macro-F1 is averaged over the 12 classes present in those test rows.

## How "exceeds the spread" is decided

Each value is a mean ± sample standard deviation over three seeds. A difference **exceeds the
spread** here if it is larger than the bigger of the two groups' standard deviations.

This is a rule of thumb, not a significance test. With three seeds, no p-values are claimed. The
seeds change only the initial weights and the training shuffle, so the spread does not cover
a different data sample or partition.

## Results

| Setting | FedAvg macro-F1 | Quality-aware macro-F1 | FedAvg accuracy | Quality-aware accuracy |
|---|---|---|---|---|
| alpha 0.1 | 0.3692 ± 0.0163 | 0.3723 ± 0.0143 | 0.9186 | 0.9174 |
| alpha 0.5 (reference, no balancing) | 0.5429 ± 0.0322 | 0.5273 ± 0.0308 | 0.9651 | 0.9640 |
| alpha 1.0 | 0.5674 ± 0.0004 | 0.5666 ± 0.0004 | 0.9711 | 0.9701 |
| alpha 10 | 0.5813 ± 0.0172 | 0.5750 ± 0.0079 | 0.9678 | 0.9676 |
| alpha 0.5, class weights | 0.6056 ± 0.0286 | 0.6077 ± 0.0260 | 0.9322 | 0.9341 |
| alpha 0.5, SMOTE | 0.6889 ± 0.0022 | 0.6888 ± 0.0029 | 0.9639 | 0.9636 |
| alpha 0.5, SMOTE + class weights | 0.5882 ± 0.0022 | 0.5884 ± 0.0034 | 0.9266 | 0.9267 |

Centralised baseline (no balancing): macro-F1 0.6924 ± 0.0109, accuracy 0.9865.

## Comparison 1: quality-aware vs FedAvg (null result)

Macro-F1, quality-aware minus FedAvg:

| Setting | Mean difference | Larger group std | Exceeds spread? | Seeds where quality-aware is higher |
|---|---|---|---|---|
| alpha 0.1 | +0.0031 | 0.0163 | No | 2 of 3 |
| alpha 0.5 | -0.0156 | 0.0322 | No | 0 of 3 |
| alpha 1.0 | -0.0008 | 0.0004 | Yes, but negligible and against quality-aware | 0 of 3 |
| alpha 10 | -0.0063 | 0.0172 | No | 0 of 3 |
| class weights | +0.0022 | 0.0286 | No | 2 of 3 |
| SMOTE | -0.0001 | 0.0029 | No | 2 of 3 |
| SMOTE + class weights | +0.0002 | 0.0034 | No | 1 of 3 |

- There is no evidence here that quality-aware aggregation improves on FedAvg, even at alpha 0.1,
  where client data differ most.
- The alpha 1.0 gap passes the rule only because the spread there is unusually small. At 0.0008
  macro-F1 it has no practical meaning, and it favours FedAvg. Accuracy and weighted-F1 at alpha 1.0
  show the same pattern, with gaps of about 0.001.
- Most of the alpha 0.5 gap comes from seed 21 (-0.0449). The other two seeds differ by less than 0.002.
- This does not prove the two methods are equivalent. It covers one quality score (validation
  macro-F1 on 1,000 rows), five clients and three seeds.

## Comparison 2: heterogeneity (alpha)

Macro-F1 difference, with the larger group std in brackets:

| Comparison | FedAvg | Exceeds? | Quality-aware | Exceeds? |
|---|---|---|---|---|
| 0.1 vs 0.5 | -0.1737 (0.0322) | Yes | -0.1550 (0.0308) | Yes |
| 1.0 vs 0.5 | +0.0245 (0.0322) | No | +0.0393 (0.0308) | Yes, narrowly |
| 10 vs 0.5 | +0.0384 (0.0322) | Yes, narrowly | +0.0478 (0.0308) | Yes |
| 10 vs 1.0 | +0.0139 (0.0172) | No | +0.0084 (0.0079) | Yes, barely |

- The alpha 0.1 drop is clear: it appears in every seed and both methods, and accuracy falls from
  about 0.965 to 0.918.
- Above alpha 0.5 there is no clean trend. Macro-F1 is slightly higher at alpha 10 than at 1.0, but
  accuracy is slightly lower (FedAvg 0.9678 vs 0.9711).
- Which rare classes are learned changes with the partition. SSH-Patator has F1 0.82 (FedAvg) at
  alpha 0.1, 0 at alpha 1.0 and 0.73 at alpha 10.
- **Limits:** each alpha uses one partition draw (partition seed 42), so the effect of alpha cannot be
  separated from the luck of that draw. Alpha 0.5 uses the original `f1/data` partition; the others
  come from `make_partitions.py`. Client sizes also change with alpha.

## Comparison 3: local balancing at alpha 0.5

Macro-F1 difference, with the larger group std in brackets:

| Comparison | FedAvg | Exceeds? | Quality-aware | Exceeds? |
|---|---|---|---|---|
| Class weights vs none | +0.0626 (0.0322) | Yes | +0.0804 (0.0308) | Yes |
| SMOTE vs none | +0.1460 (0.0322) | Yes | +0.1615 (0.0308) | Yes |
| Both vs none | +0.0453 (0.0322) | Yes | +0.0611 (0.0308) | Yes |
| **Both vs SMOTE alone** | **-0.1007 (0.0022)** | **Yes, worse** | **-0.1004 (0.0034)** | **Yes, worse** |
| Both vs class weights alone | -0.0174 (0.0286) | No | -0.0193 (0.0260) | No |

### SMOTE alone

- Macro-F1 improves in every seed. Accuracy does not change beyond the spread (-0.0012 and -0.0005).
- FTP-Patator goes from never predicted to F1 0.73. SSH-Patator goes from unstable (0 in one seed) to a
  steady 0.76.
- Some gains are weak in practice. Bot reaches F1 0.26 with precision of only 0.14-0.19, and
  Web Attack - XSS reaches 0.13 with precision of 0.06-0.07, so most of those alerts are false alarms.
- Web Attack - Brute Force stays at F1 0.

### Class weights alone

- Macro-F1 improves, but accuracy falls by about 0.03, well beyond the spread. Rare classes are
  over-predicted: SSH-Patator recall is 0.99 but precision is only 0.14-0.15.

### SMOTE + class weights (negative result)

- Adding class weights to SMOTE removes about 0.10 macro-F1 and 0.037 accuracy in every seed and
  both methods. It is not reliably different from class weights alone on macro-F1.
- SSH-Patator falls from 0.76 to 0.25 because precision drops from about 0.61 to 0.15. Bot falls from
  0.26 to 0.07, with precision of 0.03-0.04.
- A likely reason is over-correction: SMOTE already adds rare-class rows, and the weights then push
  the model further towards those classes. This was not tested separately. Only one SMOTE target
  (1,000 rows per class) and one weight cap (10) were tried.

### Caveat: SMOTE also means more training

SMOTE adds 40,054 synthetic rows per round to 90,494 real ones, so clients take about 44% more
training steps. Some of the gain could come from extra training rather than balancing. A control with
the same number of steps was not run. Aggregation weights are unaffected, because `num-examples`
always counts real rows only.

SMOTE skipped classes with a single local row: DDoS and DoS slowloris on client 1, Infiltration on
client 3 and Web Attack - Sql Injection on client 5. Other clients could still oversample those classes
if they held at least two rows.

## Comparison 4: against the centralised baseline

| Comparison (FedAvg) | Macro-F1 | Exceeds? | Accuracy | Exceeds? |
|---|---|---|---|---|
| No balancing vs centralised | -0.1495 | Yes | -0.0214 | Yes |
| SMOTE vs centralised | -0.0035 | No | -0.0226 | Yes |

- With SMOTE, federated macro-F1 is level with the centralised baseline, but accuracy and weighted-F1
  remain about 0.02 lower. Quality-aware gives the same picture.
- This is not a like-for-like win: the centralised model had no balancing. Centralised training with
  SMOTE was not run and might score higher.

## Classes absent from the test rows

**Heartbleed, Infiltration and Web Attack - Sql Injection have no rows in the 50,000 test rows.** These
runs say nothing about detecting them. They are excluded from macro-F1, not counted as zero.

Several classes that are present have very few rows: Web Attack - XSS 14, Web Attack - Brute Force 24
and Bot 33. Their F1 can move a lot on a handful of predictions.

## INVALID rows: do not use

Rows named `INVALID_sweep_v1_unshuffled_partitions` are kept only as a record. `make_partitions.py`
originally wrote rows grouped by source instead of shuffled. Runs train on the first 5% of each file,
so clients saw a badly skewed sample: at alpha 10, client 1's file was 5.9% DDoS, but its first 5% had
none. Those runs measure that bug, not heterogeneity.

The fix is commit `07bfd96`. The sweep was rerun in full on shuffled partitions (`runs/sweep_v2`), and
only those rows (`sweep`) are used above. The reference, ablation and centralised runs use the
original, already shuffled `f1/data` and were not affected.

## Other context

- Rows named `original_controlled_unordered` are the October controlled runs, made before client
  updates were added in a fixed order. They agree closely with the reference (macro-F1 0.5431 vs 0.5429
  for FedAvg, 0.5261 vs 0.5273 for quality-aware).
- All runs use the saved scaler, which was fitted on an older 55,517-row sample, not on the `f1/data`
  training split. It is the same for every method here, but absolute scores could change with a
  train-only scaler.
- These are CPU-scale results on 5% of the training data, not full-dataset results.
