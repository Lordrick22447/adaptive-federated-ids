import sys
from pathlib import Path

import pytest
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fedids import task  # noqa: E402


class FixedPredictions(nn.Module):
    def __init__(self, preds, n_classes=15):
        super().__init__()
        self.logits = torch.nn.functional.one_hot(torch.tensor(preds), n_classes).float()

    def forward(self, x):
        return self.logits


Y = torch.tensor([0, 0, 0, 1, 1, 4])
PREDS = [0, 0, 1, 1, 7, 4]  # class 7 is predicted but absent from Y


def rows():
    return {r["label"]: r for r in task.per_class_metrics(FixedPredictions(PREDS), torch.zeros(6, 70), Y)}


def test_one_row_per_encoder_class():
    _, encoder, _ = task.preprocessing()
    assert list(rows()) == [str(c) for c in encoder.classes_]


def test_values_for_known_predictions():
    _, encoder, _ = task.preprocessing()
    r = rows()
    c0, c1, c4, c7 = (str(encoder.classes_[i]) for i in (0, 1, 4, 7))
    # class 0: TP=2, FP=0, FN=1
    assert (r[c0]["support"], r[c0]["predicted"]) == (3, 2)
    assert r[c0]["precision"] == pytest.approx(1.0)
    assert r[c0]["recall"] == pytest.approx(2 / 3)
    assert r[c0]["f1"] == pytest.approx(0.8)
    # class 1: TP=1, FP=1, FN=1
    assert r[c1]["precision"] == pytest.approx(0.5) and r[c1]["recall"] == pytest.approx(0.5)
    assert r[c4]["f1"] == pytest.approx(1.0)
    # class 7 predicted once but absent from the true labels
    assert (r[c7]["support"], r[c7]["predicted"], r[c7]["precision"], r[c7]["in_macro_average"]) == (0, 1, 0.0, 0)


def test_in_macro_average_matches_evaluate_macro_f1():
    r = rows().values()
    included = [row["f1"] for row in r if row["in_macro_average"]]
    assert len(included) == 3
    macro = task.evaluate(FixedPredictions(PREDS), torch.zeros(6, 70), Y)["macro_f1"]
    assert sum(included) / len(included) == pytest.approx(macro)
    assert sum(row["support"] for row in r) == len(Y)
