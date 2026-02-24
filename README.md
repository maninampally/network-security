
# Network Security (FastAPI + ML)

Full documentation: see `docs/PROJECT_DOCUMENTATION.md`.

This repo serves a FastAPI app with two main endpoints:

- `GET /train` – runs the training pipeline (requires MongoDB connection string)
- `POST /predict` – upload a CSV and get predictions (also saves `prediction_output.csv`)

## Prerequisites

- Python 3.10+ (local)
- (Optional) Docker
- MongoDB connection string for training (`MONGO_DB_URL` or `MONGODB_KEY`)

## Environment variables

Copy `.env.example` to `.env` and fill values (or set them in your shell/CI):

- `MONGO_DB_URL` (or `MONGODB_KEY`) – required for `/train`
- AWS env vars are only required if your pipeline syncs artifacts to S3.

Security note:

- Never commit real secrets (MongoDB URLs, AWS keys) to git.
- If credentials were ever committed previously, rotate them in MongoDB/AWS and consider cleaning git history.

## Run locally (Windows)

```powershell
cd C:\Users\bhoop\Desktop\network

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

python -m uvicorn app:app --reload --host 127.0.0.1 --port 8080
```

Open:

- `http://127.0.0.1:8080/docs`

## Train (local)

In Swagger: `GET /train`.

Notes:

- If MongoDB is not configured, `/train` returns `400` with a clear message.

## Predict (local)

In Swagger: `POST /predict` → upload `Network_Data/phisingData.csv`.

The API returns a small JSON summary (to prevent Swagger UI freezing) and writes the full output to:

- `prediction_output.csv`

## Predict via Python (recommended)

```powershell
.\.venv\Scripts\python -c "import requests; f=open('Network_Data/phisingData.csv','rb'); r=requests.post('http://127.0.0.1:8080/predict', files={'file': f}); print(r.status_code); print(r.json())"
```

## Deployment notes (GitHub Actions → ECR → EC2 runner)

The deployment workflow runs the container with AWS env vars and also passes MongoDB env vars if you add them as GitHub Secrets:

- `MONGO_DB_URL` (preferred) and/or `MONGODB_KEY`

After deployment, open:

- `http://<EC2_PUBLIC_IP>:8080/docs`

