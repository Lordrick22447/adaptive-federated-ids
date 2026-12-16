"""Flower ClientApp: each simulated client trains the global MLP on its own partition."""

import math

from flwr.app import ArrayRecord, Context, Message, MetricRecord, RecordDict
from flwr.clientapp import ClientApp

from fedids.task import (
    MLP, class_bitmask, evaluate, load_split, local_balance, partition_train_rows, preprocessing,
    round_seed, rows_for_fraction, smote_matched_steps, train,
)

app = ClientApp()


def _client_id(context):
    # Simulation assigns partition-id 0..N-1; data files are client_1..client_N.
    return int(context.node_config["partition-id"]) + 1


@app.train()
def train_fn(msg: Message, context: Context):
    cfg = msg.content["config"]
    cid = _client_id(context)
    model = MLP()
    model.load_state_dict(msg.content["arrays"].to_torch_state_dict())

    data_dir = cfg.get("data-dir", "")
    partition_rows = partition_train_rows(cid, data_dir)
    fraction = float(cfg["train-fraction"])
    # A train fraction keeps client sizes proportional; otherwise use the fixed row cap (0 = all).
    max_rows = rows_for_fraction(partition_rows, fraction) if fraction > 0 else int(cfg["max-train-rows"])
    x, y = load_split(f"client_{cid}_train", max_rows, data_dir)
    # FedAvg injects "server-round", so each round gets a fresh but reproducible shuffle.
    server_round = int(cfg["server-round"])
    seed = round_seed(cfg["seed"], cid, server_round)

    # Local balancing on this client's training rows only (validation/test stay real).
    _, encoder, _ = preprocessing()
    x, y, weight, bal = local_balance(
        x, y, str(cfg.get("balancing", "none")), seed, len(encoder.classes_),
        smote_target=int(cfg.get("smote-target", 1000)), weight_cap=float(cfg.get("class-weight-cap", 10.0)),
    )

    epochs, batch_size = int(cfg["local-epochs"]), int(cfg["batch-size"])
    if str(cfg.get("step-match", "none")) == "smote":
        # Control: real rows only, but as many optimizer steps as SMOTE would give this client.
        steps = smote_matched_steps(y, epochs, batch_size, int(cfg.get("smote-target", 1000)))
    else:
        steps = epochs * math.ceil(len(y) / batch_size)
    train_loss = train(
        model, x, y,
        epochs=epochs,
        lr=float(cfg["lr"]),
        batch_size=batch_size,
        seed=seed,
        class_weight=weight,
        total_steps=steps,
    )

    xv, yv = load_split(f"client_{cid}_val", int(cfg["max-eval-rows"]), data_dir)
    val = evaluate(model, xv, yv)

    metrics = MetricRecord({
        # Real training rows only: synthetic SMOTE rows must not change aggregation weights.
        "num-examples": bal["real_rows"],
        "synthetic-rows": bal["synthetic"],
        "local-steps": steps,
        # Which classes SMOTE oversampled / skipped (single local row) this round, as class bitmasks;
        # the server decodes them to names in client_train_metrics.csv.
        "smote-oversampled": class_bitmask(bal["oversampled"]),
        "smote-skipped": class_bitmask(bal["skipped"]),
        "smote-k-min": min(bal["oversampled"].values(), default=0),
        "client-id": cid,
        "partition-train-rows": partition_rows,
        "train-loss": train_loss,
        "val-loss": val["loss"],
        "val-macro-f1": val["macro_f1"],
        "val-accuracy": val["accuracy"],
    })
    content = RecordDict({"arrays": ArrayRecord(model.state_dict()), "metrics": metrics})
    return Message(content=content, reply_to=msg)


@app.evaluate()
def evaluate_fn(msg: Message, context: Context):
    cfg = msg.content["config"]
    cid = _client_id(context)
    model = MLP()
    model.load_state_dict(msg.content["arrays"].to_torch_state_dict())
    xv, yv = load_split(f"client_{cid}_val", int(cfg["max-eval-rows"]), cfg.get("data-dir", ""))
    val = evaluate(model, xv, yv)
    metrics = MetricRecord({
        "num-examples": len(yv),
        "client-id": cid,
        "eval-loss": val["loss"],
        "eval-accuracy": val["accuracy"],
        "eval-macro-f1": val["macro_f1"],
    })
    return Message(content=RecordDict({"metrics": metrics}), reply_to=msg)
