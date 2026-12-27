"""Count real training rows per class for each simulated site in f1/data (read-only).

Writes analysis/site_mix.json, which the website's architecture page shows.
Run from f1/:  .venv\\Scripts\\python analysis\\site_mix.py
"""

import json
from pathlib import Path

import pandas as pd

F1_DIR = Path(__file__).resolve().parent.parent
OUT = F1_DIR / "analysis" / "site_mix.json"

sites = []
for i in range(1, 6):
    counts = pd.read_csv(F1_DIR / "data" / f"client_{i}_train.csv", usecols=["Label"])["Label"].value_counts()
    sites.append({"client": i, "trainRows": int(counts.sum()), "classes": {k: int(v) for k, v in counts.items()}})
OUT.write_text(json.dumps({"source": "f1/data/client_*_train.csv", "sites": sites}, indent=2), encoding="utf-8")
print(json.dumps(sites))
