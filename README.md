# FedIDS: Adaptive Federated Intrusion Detection

**An intrusion detector that five organisations train together without sharing their network traffic.**

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-MLP-EE4C2C?logo=pytorch&logoColor=white)
![Flower 1.42](https://img.shields.io/badge/Flower-1.42-F2B705)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)

![The FedIDS home page](docs/images/home.png)

## Contents

- [About the project](#about-the-project)
- [Features](#features)
- [How it is built](#how-it-is-built)
- [Install and run](#install-and-run)
- [How to use it](#how-to-use-it)
- [Results](#results)
- [Challenges and lessons](#challenges-and-lessons)
- [Limits and future work](#limits-and-future-work)
- [Tests](#tests)
- [Contributing](#contributing)
- [Credits](#credits)
- [Licence](#licence)

## About the project

This is a final-year project: *Adaptive Quality-Aware Federated Learning for Privacy-Preserving Cyber Attack
Detection under Non-IID Data Distribution*.

**The problem.** A detector learns best from many kinds of attack, but one organisation only sees some of them.
Pooling everyone's network traffic would help, but that traffic is private.

**The idea.** In federated learning, each organisation trains on its own traffic and shares only the trained model.
A server blends the models and sends the result back. This project also tests whether giving more say to the
better-performing sites improves the blend.

**What it does.** The app shows the trained models at work: catching attacks in recorded traffic, checking logs, and
explaining each decision. The five organisations are simulated by splitting one public dataset unevenly.

## Features

- **Live detection:** replays recorded traffic through the model. Send in an attack, see if it is caught, and why.
- **Check a log:** choose the shared model or one site's own model. A second, different model then re-checks every
  row for anything missed.
- **How it works:** an animated replay of a real training run, and a step-by-step look inside one decision.
- **Train one for real:** starts a short federated training run on your computer and shows each round's score.
- **Results:** what the experiments found, including what did not work.

## How it is built

```mermaid
flowchart LR
  subgraph Sites["Five simulated sites"]
    S1["Site 1"]
    S2["Site 2"]
    S3["Site 3"]
    S4["Site 4"]
    S5["Site 5"]
  end
  S1 & S2 & S3 & S4 & S5 <-->|"model only, no traffic"| Server["Flower server<br/>blends the models"]
  Server --> Global["Global model"]
  Global --> API["FastAPI backend"]
  Forest["Second checker<br/>federated random forest"] --> API
  API --> Web["React website"]
```

| Technology | Why it is used |
|---|---|
| **Flower** | Runs the federated training: five clients, one server, custom blending rules |
| **PyTorch** | The detector, a small neural network: 70 inputs, 128 neurons, 15 outputs |
| **scikit-learn, imbalanced-learn** | The second checker, scaling, scoring and SMOTE |
| **FastAPI** | Serves the models from Python, where they were trained |
| **React, Vite, Tailwind CSS** | The interactive website |

| Folder | Contents |
|---|---|
| `src` | The website |
| `backend` | The API. See [its README](backend/README.md) |
| `f1` | Federated training, experiments and analysis. Saved runs are in `f1/runs` |
| `artifacts` | Earlier saved models and results |
| `sample_logs` | Two example logs |
| `docs` | Project audit and screenshots |

## Install and run

You need [Git](https://git-scm.com), [Node.js 22](https://nodejs.org) and
[Python 3.11](https://www.python.org/downloads/). The commands are for Windows PowerShell.

**1. Get the code**

```powershell
git clone https://github.com/Lordrick22447/adaptive-federated-ids.git
cd adaptive-federated-ids
```

**2. Start the backend**, from the project folder:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --port 8000
```

**3. Start the website**, in a second terminal, also from the project folder:

```powershell
npm install
npm run dev
```

**4. Open <http://localhost:5173>** in your browser. No login is needed.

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

## How to use it

### Watch it detect attacks

Open **Live detection** and press an attack, such as **Port scan**. Ten recorded connections of that attack join the
traffic. The panel on the right shows the verdict and the readings behind it.

![Live detection catching a port scan](docs/images/live-detection.png)

### Check a log

1. Open **Check a log** and choose the global model or one of the five sites.
2. Press **Check this log** on an example, or choose your own file.
3. Read what was detected, then look at **Possible misses** and **Doubtful alerts** from the second check.

![Results of checking the web server attack log](docs/images/check-a-log.png)

Your own log must be a CSV made by CICFlowMeter with the CICIDS2017 column names. Text logs, such as web server or
system logs, do not hold the measurements the models need. The examples are in [`sample_logs`](sample_logs).

### See how the training works

Open **How it works** and press **Play**, or step through with the arrows. Select a site or the server to look inside.

![Five sites sending their models to the server](docs/images/how-it-works.png)

## Results

Scores are on 50,000 test connections. Macro-F1 treats every attack type equally; 1 is perfect.

| Question | Answer |
|---|---|
| Does extra practice on rare attacks help? | Yes. Made-up examples (SMOTE) raised FedAvg's macro-F1 from 0.543 to 0.689. Longer training alone reached 0.622. |
| Does weighting sites by quality help? | No consistent difference from FedAvg: +0.0003 on average over 27 matched pairs, higher in 13. |
| Is sharing better than training alone? | For four of the five sites, in all 5 seeds. Site 3 did better alone every time. |
| Does a second check help? | Yes. It found 92.8% of the attacks the global model missed (5 seeds). On its own, it also beat the global model. |

![Scores for each way of handling rare attacks](docs/images/results.png)

Full notes: [rare attacks and data splits](f1/analysis/step4_20261216/NOTES.md),
[sites and the second checker](f1/analysis/log_check_seeds/NOTES.md).

## Challenges and lessons

- **Rare attacks were ignored.** Some attacks have very few examples, so the first models rarely caught them. SMOTE
  helped, but control runs showed that extra training steps alone give more than half of the same gain.
- **A data bug gave misleading results.** Rows in some training files were not shuffled, so sites saw a badly skewed
  sample. The files were fixed, the experiments rerun, and the old runs marked invalid.
- **The main idea did not beat the standard method.** Repeating runs with several seeds and data splits
  showed no reliable difference. That is reported as it is.
- **Accuracy can mislead.** Most traffic is normal, so a model can score high while missing rare attacks. That is why
  macro-F1 is the main score here.

## Limits and future work

**Limits**

- The app replays recorded traffic. It does not watch a live network.
- There is one dataset, from 2017, and the organisations are simulated.
- Runs use 5% of the training data for 10 rounds.
- Heartbleed, Infiltration and SQL injection do not appear in the test rows, so nothing here shows whether they can be
  detected.
- Sharing models instead of traffic is not a formal privacy guarantee. No privacy attack was tested.

**Ideas for later**

- Train on the full dataset, and test on newer traffic.
- Compare the sites and the second checker on more data splits.
- Add a formal privacy method, such as differential privacy or secure aggregation.
- Read network captures directly, instead of needing a CICFlowMeter file.

## Tests

From the project folder:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q tests
```

For the training code, run the same command in `f1`. Backend tests that need the dataset are skipped without it.

## Contributing

This is a final-year project, so it is not open to outside contributions at the moment. If you have access and find a
problem, please open an issue that says what you did, what you expected and what happened.

Never commit API keys, passwords or `.env` files. The `.gitignore` blocks the common ones.

## Credits

Built by [Lordrick22447](https://github.com/Lordrick22447).

- **Dataset:** [CICIDS2017](https://www.unb.ca/cic/datasets/ids-2017.html), Canadian Institute for Cybersecurity.
  I. Sharafaldin, A. H. Lashkari and A. A. Ghorbani, "Toward Generating a New Intrusion Detection Dataset and
  Intrusion Traffic Characterization", ICISSP 2018.
- **FedAvg:** B. McMahan et al.,
  ["Communication-Efficient Learning of Deep Networks from Decentralized Data"](https://arxiv.org/abs/1602.05629), 2017.
- **SMOTE:** N. V. Chawla et al., ["SMOTE: Synthetic Minority Over-sampling Technique"](https://arxiv.org/abs/1106.1813), 2002.
- **Visual style:** inspired by [TrendAI Security](https://www.trendaisecurity.com/). None of its logos, text or images
  are used.

## Licence

No licence has been chosen yet, so all rights are reserved. The dataset has its own terms from its authors.
