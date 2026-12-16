"""Flower ServerApp: FedAvg (sample-count weights) or quality-aware aggregation (see strategy.py)."""

import csv
import json

import torch
from flwr.app import ArrayRecord, ConfigRecord, Context, MetricRecord
from flwr.serverapp import Grid, ServerApp
from flwr.serverapp.strategy.strategy_utils import aggregate_metricrecords

from fedids import strategy as quality
from fedids.task import MLP, evaluate, load_split, per_class_metrics, preprocessing

CLIENT_CONFIG_KEYS = ("max-train-rows", "train-fraction", "max-eval-rows", "local-epochs", "lr", "batch-size", "seed",
                      "data-dir", "balancing", "smote-target", "class-weight-cap", "step-match")
# Defaults for settings older configs may not have.
CLIENT_CONFIG_DEFAULTS = {"data-dir": "", "balancing": "none", "smote-target": 1000, "class-weight-cap": 10.0,
                          "step-match": "none"}
SMOTE_LOG_KEYS = ("smote-oversampled", "smote-skipped")
# Both aggregate client replies in client-id order, so a seed reproduces bit-for-bit.
STRATEGIES = {"fedavg": quality.OrderedFedAvg, "quality_aware": quality.QualityAwareFedAvg}
# Per-client bookkeeping keys that should not be averaged into round-level metrics.
PER_CLIENT_KEYS = ("client-id", "partition-train-rows", "synthetic-rows", "local-steps", *SMOTE_LOG_KEYS, "smote-k-min", quality.RAW_KEY, quality.WEIGHT_KEY, quality.USED_SCORE_KEY, quality.FALLBACK_KEY)


def _write_csv(path, rows):
    if not rows:
        return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _decode_classes(mask):
    _, encoder, _ = preprocessing()
    return [str(c) for i, c in enumerate(encoder.classes_) if mask >> i & 1]


def build_server_app(cfg, out_dir):
    """ServerApp for one run. `cfg` holds run settings; outputs are written to `out_dir`."""
    app = ServerApp()
    client_rows = []   # one row per client per round (train phase)
    round_rows = []    # one row per round: centralised test metrics
    current = {"round": 0}

    def train_metrics_aggr(records, weighting_key):
        current["round"] += 1
        total = sum(next(iter(r.metric_records.values()))[weighting_key] for r in records)
        for r in records:
            m = dict(next(iter(r.metric_records.values())))
            m["round"] = current["round"]
            m["fedavg-weight"] = m[weighting_key] / total
            for key in SMOTE_LOG_KEYS:  # bitmask -> readable class names for the CSV log
                if key in m:
                    m[f"{key}-classes"] = ";".join(_decode_classes(int(m[key])))
            client_rows.append(m)
        agg = aggregate_metricrecords(records, weighting_key)
        for key in PER_CLIENT_KEYS:
            agg.pop(key, None)
        return agg

    def evaluate_aggr(records, weighting_key):
        agg = aggregate_metricrecords(records, weighting_key)
        agg.pop("client-id", None)
        return agg

    test_x, test_y = load_split("test", cfg["max-test-rows"], cfg.get("data-dir") or None)

    def central_evaluate(server_round, arrays):
        model = MLP()
        model.load_state_dict(arrays.to_torch_state_dict())
        metrics = evaluate(model, test_x, test_y)
        round_rows.append({"round": server_round, "test-rows": len(test_y), **metrics})
        # Rewritten each round so progress can be read while the run is still going;
        # the final contents are the same as writing it once at the end.
        _write_csv(out_dir / "test_metrics.csv", round_rows)
        return MetricRecord(metrics)

    @app.main()
    def main(grid: Grid, context: Context):
        torch.manual_seed(cfg["seed"])
        initial = ArrayRecord(MLP().state_dict())
        strategy = STRATEGIES[cfg["strategy"]](
            fraction_train=1.0,
            fraction_evaluate=1.0,
            min_train_nodes=cfg["num-clients"],
            min_evaluate_nodes=cfg["num-clients"],
            min_available_nodes=cfg["num-clients"],
            train_metrics_aggr_fn=train_metrics_aggr,
            evaluate_metrics_aggr_fn=evaluate_aggr,
        )
        # ConfigRecord cannot hold None; a null row cap (unused when train-fraction is set) is sent as 0.
        values = {k: cfg.get(k, CLIENT_CONFIG_DEFAULTS.get(k)) for k in CLIENT_CONFIG_KEYS}
        client_cfg = ConfigRecord({k: (0 if v is None else int(v) if isinstance(v, bool) else v)
                                   for k, v in values.items()})
        result = strategy.start(
            grid=grid,
            initial_arrays=initial,
            num_rounds=cfg["rounds"],
            train_config=client_cfg,
            evaluate_config=client_cfg,
            evaluate_fn=central_evaluate,
        )

        final_state = result.arrays.to_torch_state_dict()
        torch.save(final_state, out_dir / "global_model.pt")
        # Per-class breakdown of the final global model on the same test rows as test_metrics.csv.
        final_model = MLP()
        final_model.load_state_dict(final_state)
        _write_csv(
            out_dir / "test_per_class_final.csv",
            [{"round": cfg["rounds"], **row} for row in per_class_metrics(final_model, test_x, test_y)],
        )
        _write_csv(out_dir / "client_train_metrics.csv", client_rows)
        _write_csv(out_dir / "test_metrics.csv", round_rows)
        client_eval = [
            {"round": rnd, **dict(m)} for rnd, m in sorted(result.evaluate_metrics_clientapp.items())
        ]
        _write_csv(out_dir / "client_eval_metrics.csv", client_eval)
        (out_dir / "status.json").write_text(
            json.dumps({"completed": True, "rounds": cfg["rounds"]}, indent=2), encoding="utf-8"
        )

    return app
