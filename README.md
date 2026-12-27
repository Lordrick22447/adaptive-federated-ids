# Adaptive Federated IDS

A network intrusion detector trained by five simulated organisations together, without any of them sharing
their network traffic. Final-year project: *Adaptive Quality-Aware Federated Learning for
Privacy-Preserving Cyber Attack Detection under Non-IID Data Distribution*.

It has two parts: the federated learning experiments (Flower and PyTorch), and a web app that shows the trained
models at work.

## The app

| Page | What it does |
|---|---|
| **Live detection** | Replays recorded traffic through the trained model. Send in an attack and see whether it is caught, and why. |
| **Check a log** | Give it a connection log and choose the global model or one site's own model. A second, different model re-checks every row for anything missed. |
| **How it works** | An animated replay of a real saved training run, and a step-by-step look at one decision. You can also start a short real training run. |
| **Results** | What the experiments found, including what did not work. |

Traffic is replayed from the public CICIDS2017 dataset. The app does not watch a live network.

## Main results

Scores are on 50,000 test connections. Macro-F1 treats every attack type equally; 1 is perfect.

| Finding | Result |
|---|---|
| Made-up examples of rare attacks (SMOTE) | Raised FedAvg's macro-F1 from 0.543 to 0.689. Longer training alone reached 0.622. |
| Quality-aware weighting against FedAvg | No consistent difference: +0.0003 on average over 27 matched pairs, higher in 13. |
| Global model against each site alone (5 seeds) | Beat four of the five sites every time, and lost to Site 3 every time. |
| Second checker, a federated random forest (5 seeds) | Found 92.8% of the attacks the global model missed. On its own it beat the global model. |

Full notes: [balancing and data splits](f1/analysis/step4_20261216/NOTES.md),
[sites and the second checker](f1/analysis/log_check_seeds/NOTES.md).

### Limits

- The five organisations are simulated by splitting one dataset from 2017.
- Runs use 5% of the training data for 10 rounds.
- Heartbleed, Infiltration and SQL injection do not appear in the test rows, so nothing here shows whether they
  can be detected.
- Sharing model weights instead of traffic is not a formal privacy guarantee. No privacy attack was tested.

## Run it

You need Node.js 22 and Python 3.11. These commands are for Windows PowerShell, starting in the project folder.

**Backend** (first terminal):

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --port 8000
```

**Website** (second terminal):

```powershell
npm install
npm run dev
```

Then open <http://localhost:5173>.

### Add the dataset

The training runs and their models are included. The dataset is too large for the repository, so it is a separate
download: `f1-data.zip` (284 MB) on the
[Releases page](https://github.com/Lordrick22447/adaptive-federated-ids/releases).

Extract it into the `f1` folder, so that `f1/data/test.csv` exists. From the project folder:

```powershell
Expand-Archive "$HOME\Downloads\f1-data.zip" -DestinationPath f1
```

Without the dataset, the website still works, but Live detection and the built-in sample log use a small set of
demo rows.

### Train models yourself

Only needed for new experiments and for the "Train one for real" button. Requires the dataset.

```powershell
cd f1
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_fedavg.py --help
```

The extra data splits used in the experiments (`f1/partitions`, 13 GB) are not included. `make_partitions.py`
creates them again.

## Logs you can check

The log must be a CSV made by CICFlowMeter with the CICIDS2017 column names. Text logs, such as web server or
system logs, do not hold the measurements the models need. Two examples are in [`sample_logs`](sample_logs).

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q tests
```

Run the same command in `f1` for the training code. Backend tests that need the local data or runs are skipped
without them.

## Folders

| Folder | Contents |
|---|---|
| `src` | The website (React, Vite, Tailwind) |
| `backend` | The API (FastAPI). See [its README](backend/README.md) |
| `f1` | Federated training, experiments and analysis (Flower, PyTorch). Saved runs are in `f1/runs` |
| `artifacts` | Earlier saved models and results |
| `sample_logs` | Two example logs |
| `docs` | Project audit |
