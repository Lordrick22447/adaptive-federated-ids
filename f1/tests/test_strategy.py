import csv
import math
import sys
from pathlib import Path

import numpy as np
import pytest

F1_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(F1_DIR))

from flwr.app import ArrayRecord, MetricRecord, RecordDict  # noqa: E402
from flwr.serverapp.strategy.strategy_utils import aggregate_arrayrecords  # noqa: E402

from fedids.strategy import SCORE_FLOOR, aggregate_quality, quality_weights  # noqa: E402


def test_weights_are_normalised_and_proportional():
    n = [100, 300, 600]
    q = [0.5, 0.8, 0.2]
    qw = quality_weights(n, q)
    assert math.isclose(sum(qw.weights), 1.0)
    raw = [100 * 0.5, 300 * 0.8, 600 * 0.2]
    assert qw.raw == pytest.approx(raw)
    assert qw.weights == pytest.approx([r / sum(raw) for r in raw])
    assert not any(qw.fallback)


def test_equal_scores_reduce_to_fedavg_sample_weights():
    n = [2000, 500, 1500, 1000, 5000]
    qw = quality_weights(n, [0.7] * 5)
    assert qw.weights == pytest.approx([k / sum(n) for k in n])


def test_low_scores_are_floored():
    qw = quality_weights([100, 100, 100], [0.0, 0.01, 0.5])
    assert qw.scores == pytest.approx([SCORE_FLOOR, SCORE_FLOOR, 0.5])
    assert qw.raw == pytest.approx([100 * SCORE_FLOOR, 100 * SCORE_FLOOR, 50.0])
    assert not any(qw.fallback)  # low but valid scores are not "fallbacks"


@pytest.mark.parametrize("bad", [None, float("nan"), float("inf"), -0.1, 1.5, "abc", True])
def test_invalid_scores_fall_back_to_floor(bad):
    qw = quality_weights([100, 100], [bad, 0.5])
    assert qw.fallback == [True, False]
    assert qw.scores[0] == SCORE_FLOOR
    assert qw.weights == pytest.approx([SCORE_FLOOR / (SCORE_FLOOR + 0.5), 0.5 / (SCORE_FLOOR + 0.5)])


def test_non_positive_sample_count_gets_zero_weight():
    qw = quality_weights([0, 100, -5], [0.9, 0.5, 0.9])
    assert qw.weights == pytest.approx([0.0, 1.0, 0.0])


def test_no_positive_weight_raises():
    with pytest.raises(ValueError):
        quality_weights([0, 0], [0.5, 0.5])


def test_matches_saved_noniid_quality_weights():
    # Saved artifact weights use n_k * macro-F1; all saved F1 > floor, so they must match exactly.
    path = F1_DIR.parent / "artifacts" / "noniid_aggregation_weights.csv"
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    qw = quality_weights(
        [float(r["Training Samples"]) for r in rows],
        [float(r["Local Validation Macro F1"]) for r in rows],
    )
    assert qw.weights == pytest.approx([float(r["Quality-aware Weight"]) for r in rows])


def _reply(value, n, f1):
    arrays = ArrayRecord(numpy_ndarrays=[np.full((2, 2), value, dtype=np.float32)])
    # MetricRecord cannot hold None, so a missing score is an absent key.
    values = {"num-examples": n} if f1 is None else {"num-examples": n, "val-macro-f1": f1}
    metrics = MetricRecord(values)
    return RecordDict({"arrays": arrays, "metrics": metrics})


def test_aggregate_quality_weights_parameters():
    contents = [_reply(1.0, 100, 0.9), _reply(3.0, 100, 0.1), _reply(5.0, 200, None)]
    arrays, qw = aggregate_quality(contents)
    expected = sum(w * v for w, v in zip(qw.weights, [1.0, 3.0, 5.0]))
    got = arrays.to_numpy_ndarrays()[0]
    assert np.allclose(got, expected)
    assert qw.fallback == [False, False, True]
    m = next(iter(contents[2].metric_records.values()))
    assert m["quality-score-fallback"] == 1 and m["quality-score"] == SCORE_FLOOR


def test_aggregate_quality_equal_scores_matches_fedavg():
    contents = [_reply(1.0, 100, 0.6), _reply(4.0, 300, 0.6)]
    fedavg = aggregate_arrayrecords(
        [_reply(1.0, 100, 0.6), _reply(4.0, 300, 0.6)], "num-examples"
    ).to_numpy_ndarrays()[0]
    arrays, _ = aggregate_quality(contents)
    assert np.allclose(arrays.to_numpy_ndarrays()[0], fedavg)
