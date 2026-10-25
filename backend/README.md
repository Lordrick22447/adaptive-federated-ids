# Artifact API (FastAPI)

This API serves the saved ML results from `../artifacts/` to the React dashboard, read-only. It does not train anything or run a live federation. Flower is **not integrated**, and `POST /api/predict` is **not implemented yet**.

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

## Windows setup (PowerShell, from the project root)
```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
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
The frontend still uses mock data (`USE_MOCK = true` in `src/services/api.js`). Its pages also need to handle `null` fields and the response envelope before switching to this API.
