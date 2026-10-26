# Artifact API (FastAPI)

This API serves the saved ML results from `../artifacts/` to the React dashboard, read-only. It does not train anything or run a live federation. Flower: **Integrated (simulation)**. Flower simulations run separately in `f1/`; their saved results are served read-only by `GET /api/flower-runs`. `POST /api/predict` runs real inference with the saved PyTorch MLP, scaler and label encoder. Nothing is retrained.

Each response includes:
- `status`: `ok`, `partial` or `unavailable`
- `sources`: the artifact files the data came from
- `unavailable`: fields that have no saved artifact, with the reason (their values are `null`)

If none of an endpoint's artifacts are found, it returns HTTP 503.

## Endpoints
| Endpoint | Backed by |
|---|---|
| `GET /api/health` | Lists the artifact files found |
| `GET /api/dashboard` | `quality_aware_metrics.json`, `fedavg_five_rounds.csv`, `non_iid_client_distribution.csv` |
| `GET /api/clients`, `GET /api/clients/{id}` (e.g. `client-1`) | `non_iid_client_distribution.csv`, `noniid_aggregation_weights.csv`, `quality_aware_aggregation_weights.json` |
| `GET /api/model` | Centralised and quality-aware metrics, the classification report, FedAvg round history, initial comparison, and which `.pt` files exist |
| `GET /api/dataset` | Centralised metrics JSON, non-IID client partition counts, test-set support |
| `GET /api/experiments` | Centralised, initial and non-IID comparisons; per-class, repeatability and paired macro-F1 CSVs |
| `GET /api/models` | Saved `.pt` checkpoints that can be used for inference |
| `GET /api/samples`, `GET /api/samples/{index}` | Rows of `demo_test_samples.csv`: the 70 features in the scaler's `feature_names_in_` order, plus the dataset label |
| `POST /api/predict` | Body `{"features"?: {name: number, ...70}, "model"?: "noniid_quality_aware", "sample_index"?: int}`. `features` can be omitted (or `{}`) when `sample_index` is given; the stored row is then used. Returns the prediction, softmax confidence, top-3 classes, model provenance (file, SHA-256, architecture) and `actual_label`. `actual_label` is set only when the features exactly match the stored sample. Errors: 422 invalid features, 400 unknown model, 503 artifacts unavailable. |

## Windows setup (PowerShell, from the project root)
```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Then open <http://localhost:8000/docs> or <http://localhost:8000/api/health>.

The Vite dev server (`npm run dev`, port 5173) already forwards `/api` to port 8000. CORS also allows `http://localhost:5173` directly.

To use a different artifacts folder, set it before starting the server:
```powershell
$env:ARTIFACTS_DIR = "D:\path\to\artifacts"
```

## Tests
```powershell
cd backend
python -m pytest -q tests
```

## Note
`demo_test_samples.csv` holds demonstration rows from the cleaned dataset. It is not a verified independent test set, and predictions on it do not measure generalisation.
