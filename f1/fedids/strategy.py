"""Quality-aware aggregation for Flower 1.42 (Message API).

Each client k's returned parameters are weighted by

    raw_k = n_k * max(q_k, SCORE_FLOOR),   weight_k = raw_k / sum_j raw_j

where n_k is the client's real training-sample count (`num-examples`) and q_k is
the validation macro-F1 it reported for the *current* round (`val-macro-f1`).

Fallback for missing/invalid scores: if q_k is absent, not a number, NaN/inf, or
outside [0, 1], it is treated as SCORE_FLOOR, so the client still contributes in
proportion to its sample count at the minimum quality level, and the substitution
is recorded (`quality-score-fallback` = 1). Clients with a non-positive or
non-finite n_k get weight 0. If no client has positive weight, aggregation fails.
"""

import math
from dataclasses import dataclass

from flwr.app import ArrayRecord, MetricRecord
from flwr.serverapp.strategy import FedAvg
from flwr.serverapp.strategy.strategy_utils import aggregate_arrayrecords

SCORE_FLOOR = 0.05
SCORE_KEY = "val-macro-f1"
RAW_KEY = "quality-raw-score"
WEIGHT_KEY = "quality-weight"
USED_SCORE_KEY = "quality-score"
FALLBACK_KEY = "quality-score-fallback"


def _valid_score(q):
    return (
        isinstance(q, (int, float))
        and not isinstance(q, bool)
        and math.isfinite(q)
        and 0.0 <= q <= 1.0
    )


@dataclass
class QualityWeights:
    raw: list
    weights: list
    scores: list       # score actually used (after floor / fallback)
    fallback: list     # True where the reported score was missing/invalid


def quality_weights(num_examples, scores, floor=SCORE_FLOOR):
    """Normalised weights n_k * max(q_k, floor). `scores` entries may be None/invalid."""
    used, fallback, raw = [], [], []
    for n, q in zip(num_examples, scores, strict=True):
        ok = _valid_score(q)
        s = max(float(q), floor) if ok else floor
        n_ok = isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n) and n > 0
        used.append(s)
        fallback.append(not ok)
        raw.append(float(n) * s if n_ok else 0.0)
    total = sum(raw)
    if total <= 0:
        raise ValueError("No client has a positive quality-aware weight (check num-examples).")
    return QualityWeights(raw=raw, weights=[r / total for r in raw], scores=used, fallback=fallback)


def aggregate_quality(contents, weighting_key="num-examples"):
    """Annotate each reply's MetricRecord with its quality weight and aggregate its arrays."""
    metric_records = [next(iter(c.metric_records.values())) for c in contents]
    qw = quality_weights(
        [m.get(weighting_key) for m in metric_records],
        [m.get(SCORE_KEY) for m in metric_records],
    )
    for m, raw, w, s, fb in zip(metric_records, qw.raw, qw.weights, qw.scores, qw.fallback):
        m[RAW_KEY] = raw
        m[WEIGHT_KEY] = w
        m[USED_SCORE_KEY] = s
        m[FALLBACK_KEY] = int(fb)
    return aggregate_arrayrecords(contents, RAW_KEY), qw


class QualityAwareFedAvg(FedAvg):
    """FedAvg with parameter weights n_k * max(val-macro-f1_k, 0.05). Metrics still use n_k."""

    def aggregate_train(self, server_round: int, replies) -> tuple[ArrayRecord | None, MetricRecord | None]:
        valid_replies, _ = self._check_and_log_replies(replies, is_train=True)
        if not valid_replies:
            return None, None
        contents = [msg.content for msg in valid_replies]
        arrays, _ = aggregate_quality(contents, self.weighted_by_key)
        metrics = self.train_metrics_aggr_fn(contents, self.weighted_by_key)
        return arrays, metrics
