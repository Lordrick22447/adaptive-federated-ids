"""Write two different demo logs to sample_logs/ for the "Check a log" page.

Rows are real CICIDS2017 connections from f1/data/test.csv, which no model trains on, taken after the
first 52,000 rows (used for the published scores and the built-in sample). They are drawn at random
with a fixed seed, without looking at any model's answer. The mix of attacks is chosen, so it does
not reflect a real network. The logs share no rows and no attack types.

    cd f1; .venv\\Scripts\\python.exe make_sample_logs.py
"""

from pathlib import Path

import pandas as pd

F1 = Path(__file__).resolve().parent
OUT = F1.parent / "sample_logs"
SKIP = 52_000
WEB_PORTS = [80, 443]
LOGS = {
    "log_1_web_server_attack.csv": {
        "normal": 500, "web": True,
        "attacks": {"DoS Hulk": 120, "DDoS": 80, "DoS GoldenEye": 30, "DoS slowloris": 20,
                    "DoS Slowhttptest": 20, "Web Attack - XSS": 10}},
    "log_2_break_in_attempt.csv": {
        "normal": 800, "web": False,
        "attacks": {"PortScan": 90, "SSH-Patator": 50, "FTP-Patator": 40, "Bot": 20}},
}


def main():
    df = pd.read_csv(F1 / "data" / "test.csv", skiprows=range(1, SKIP + 1)).drop_duplicates()
    OUT.mkdir(exist_ok=True)
    for seed, (name, spec) in enumerate(LOGS.items(), start=1):
        web = df["Destination Port"].isin(WEB_PORTS)
        normal = df[(df["Label"] == "BENIGN") & (web == spec["web"])]
        parts = [normal.sample(spec["normal"], random_state=seed)]
        parts += [df[df["Label"] == a].sample(n, random_state=seed) for a, n in spec["attacks"].items()]
        log = pd.concat(parts).sample(frac=1, random_state=seed)
        log.to_csv(OUT / name, index=False)
        print(name, len(log), log["Label"].value_counts().to_dict())


if __name__ == "__main__":
    main()
