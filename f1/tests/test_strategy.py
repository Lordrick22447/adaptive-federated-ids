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


# --- deterministic reply order ---------------------------------------------------------------

class _FakeReply:
    """Minimal stand-in for a Flower reply Message (has_error/has_content/content/metadata)."""

    def __init__(self, node_id, client_id=None, error=False, value=0.0, n=100):
        self.metadata = type("Meta", (), {"src_node_id": node_id})()
        self._error = error
        self.content = None if error else _reply(value, n, 0.5)
        if not error and client_id is not None:
            next(iter(self.content.metric_records.values()))["client-id"] = client_id

    def has_error(self):
        return self._error

    def has_content(self):
        return self.content is not None


def test_reply_order_sorts_by_client_id_then_errors_last():
    from fedids.strategy import reply_order
    replies = [_FakeReply(900, 3), _FakeReply(100, None, error=True), _FakeReply(500, 1), _FakeReply(700, 2)]
    ordered = sorted(replies, key=reply_order)
    assert [r.metadata.src_node_id for r in ordered] == [500, 700, 900, 100]


def test_ordered_fedavg_and_quality_aware_aggregate_in_client_order(monkeypatch):
    from flwr.serverapp.strategy import FedAvg
    from fedids.strategy import OrderedFedAvg, QualityAwareFedAvg
    seen = {}
    monkeypatch.setattr(FedAvg, "aggregate_train",
                        lambda self, rnd, replies: seen.setdefault("fedavg", [r.metadata.src_node_id for r in replies]))
    monkeypatch.setattr(FedAvg, "_check_and_log_replies",
                        lambda self, replies, is_train, validate=True: (seen.setdefault("qa", [r.metadata.src_node_id for r in replies]) and [], []))
    shuffled = [_FakeReply(3, 3), _FakeReply(1, 1), _FakeReply(2, 2)]
    OrderedFedAvg().aggregate_train(1, shuffled)
    QualityAwareFedAvg().aggregate_train(1, list(reversed(shuffled)))
    assert seen["fedavg"] == [1, 2, 3] and seen["qa"] == [1, 2, 3]


def test_aggregation_is_bit_identical_for_any_arrival_order():
    import itertools
    from fedids.strategy import reply_order
    rng = np.random.default_rng(0)
    replies = []
    for cid in range(1, 6):
        r = _FakeReply(cid * 10, cid, n=int(rng.integers(100, 1000)))
        r.content = RecordDict({"arrays": ArrayRecord(numpy_ndarrays=[rng.normal(size=(64, 64)).astype(np.float32)]),
                                "metrics": next(iter(r.content.metric_records.values()))})
        replies.append(r)
    results = set()
    for perm in itertools.islice(itertools.permutations(replies), 24):
        contents = [m.content for m in sorted(perm, key=reply_order)]
        results.add(aggregate_arrayrecords(contents, "num-examples").to_numpy_ndarrays()[0].tobytes())
    assert len(results) == 1
