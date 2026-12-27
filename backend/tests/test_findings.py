import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import findings  # noqa: E402


def test_findings_load_matches_saved_summary():
    d = findings.load()
    assert d["testRows"] == 50000
    assert d["qualityVsFedavg"]["pairs"] == 27
    labels = [b["label"] for b in d["balancing"]]
    assert labels[0] == "No balancing" and len(labels) == 5
    smote = next(b for b in d["balancing"] if b["balancing"] == "smote")
    control = next(b for b in d["balancing"] if b["experiment"] == "step_matched_control")
    assert smote["fedavg"]["mean"] > control["fedavg"]["mean"] > d["balancing"][0]["fedavg"]["mean"]
    assert [h["alpha"] for h in d["heterogeneity"]] == [0.1, 0.5, 10.0]
    assert all(len(h["fedavg"]) == 3 for h in d["heterogeneity"])


def test_site_comparison_covers_five_seeds():
    d = findings.load()["siteComparison"]
    assert len(d["seeds"]) == 5 and len(d["models"]) == 6
    for m in d["models"].values():
        assert len(m["macroF1"]["values"]) == 5
