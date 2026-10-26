"""Flower ClientApp: each simulated client trains the global MLP on its own partition."""

from flwr.app import ArrayRecord, Context, Message, MetricRecord, RecordDict
from flwr.clientapp import ClientApp

from fedids.task import MLP, evaluate, load_split, partition_train_rows, round_seed, rows_for_fraction, train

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

    partition_rows = partition_train_rows(cid)
    fraction = float(cfg["train-fraction"])
    # A train fraction keeps client sizes proportional; otherwise use the fixed row cap (0 = all).
    max_rows = rows_for_fraction(partition_rows, fraction) if fraction > 0 else int(cfg["max-train-rows"])
    x, y = load_split(f"client_{cid}_train", max_rows)
    # FedAvg injects "server-round", so each round gets a fresh but reproducible shuffle.
    server_round = int(cfg["server-round"])
    train_loss = train(
        model, x, y,
        epochs=int(cfg["local-epochs"]),
        lr=float(cfg["lr"]),
        batch_size=int(cfg["batch-size"]),
        seed=round_seed(cfg["seed"], cid, server_round),
    )

    xv, yv = load_split(f"client_{cid}_val", int(cfg["max-eval-rows"]))
    val = evaluate(model, xv, yv)

    metrics = MetricRecord({
        "num-examples": len(y),  # rows actually used for local training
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
    xv, yv = load_split(f"client_{cid}_val", int(cfg["max-eval-rows"]))
    val = evaluate(model, xv, yv)
    metrics = MetricRecord({
        "num-examples": len(yv),
        "client-id": cid,
        "eval-loss": val["loss"],
        "eval-accuracy": val["accuracy"],
        "eval-macro-f1": val["macro_f1"],
    })
    return Message(content=RecordDict({"metrics": metrics}), reply_to=msg)
