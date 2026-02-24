# Network Security Project — Final Report Documentation

## Executive summary
This project implements an end-to-end **machine learning training + inference system** for network security classification.

It provides:
- A reproducible **training pipeline** that ingests network records from **MongoDB**, validates schema/drift, transforms features, trains a classifier, and stores artifacts.
- A **FastAPI** web service with:
  - `GET /train` to run the training pipeline
  - `POST /predict` to upload a CSV and receive predictions
- **Experiment tracking** using **MLflow** with **DagsHub** as the backend.
- **Artifact synchronization** to **AWS S3**.
- **CI/CD** via **GitHub Actions** to build a Docker image, push it to **ECR**, and deploy it to an **EC2 self-hosted runner**.

The result is a system that supports both local development on Windows and cloud deployment on Linux with consistent behavior.

---

## 1) Problem statement
Phishing and malicious activity can be detected by analyzing network/session-level features. In practice, teams need:
- A repeatable process to **train** a model from stored data
- A service to **score** new data via an API
- Traceability for model performance over time (experiments + artifacts)
- A deployment pipeline to update the service reliably

This project addresses that end-to-end workflow.

---

## 2) Goals and non-goals

### Goals
1. Provide a training pipeline that can be executed locally or from the API.
2. Provide an inference API (`/predict`) that accepts a CSV upload and returns predictions.
3. Save outputs and artifacts in a structured, timestamped format.
4. Track training runs in MLflow (DagsHub).
5. Support a working Docker deployment and CI/CD pipeline.

### Non-goals
- Real-time streaming ingestion is out of scope.
- Model monitoring / retraining schedules are not fully automated (training is triggered manually).
- The project does not currently implement a full unit/integration test suite (CI steps are placeholders).

---

## 3) Technology choices (what and why)

### FastAPI
- **Why**: Quick API development + automatic Swagger docs at `/docs`.
- **Used for**: Serving `/train` and `/predict`.

### MongoDB
- **Why**: Central store for raw training records.
- **Used for**: Training data ingestion stage.

### Pandas / NumPy
- **Why**: Practical data manipulation and numeric arrays for ML.
- **Used for**: CSV read/write, DataFrame transformations, saving `.npy` arrays.

### Scikit-learn
- **Why**: Standard preprocessing and model training toolkit.
- **Used for**: KNN imputation, multiple classifiers, evaluation via F1 score.

### MLflow + DagsHub
- **Why**: Tracking metrics/models over time and viewing runs in a UI.
- **Used for**: Logging training/test metrics and model artifacts.

### AWS S3
- **Why**: Persist artifacts across machines/deployments.
- **Used for**: Syncing `artifact/` and `saved_models/` directories.

### Docker + ECR + EC2 self-hosted runner
- **Why**: Reproducible runtime and automated deploy.
- **Used for**: Containerizing the API and deploying updates.

---

## 4) Repository structure

### Top-level
- `app.py` — FastAPI application
- `Dockerfile` — container build + runtime command
- `requirements.txt` — Python dependencies
- `.github/workflows/main.yml` — CI/CD pipeline
- `.env.example` — safe template for required environment variables
- `.dockerignore` — prevents shipping local secrets/artifacts into Docker images

### Core package: `networksecurity/`
- `pipeline/training_pipeline.py` — orchestrates full training
- `components/`
  - `data_ingest.py` — MongoDB → DataFrame → train/test split
  - `data_validation.py` — schema checks + drift report
  - `data_transformation.py` — preprocessing (KNN imputation) + `.npy` arrays
  - `model_trainer.py` — train/evaluate models + MLflow logging
- `entity/`
  - `config_entity.py` — config objects for each stage
  - `artifact_entity.py` — dataclasses representing each stage output
- `constants/training_pipeline/__init__.py` — all shared constants (paths, names)
- `utils/`
  - `main_utils/utils.py` — YAML, pickle, numpy save/load, model evaluation
  - `ml_utils/model/estimator.py` — `NetworkModel` wrapper for preprocessor+model

### Generated outputs
- `artifact/<timestamp>/...` — stage outputs + drift reports
- `saved_models/<timestamp>/model.pkl` — timestamped trained model bundle
- `final_model/` — inference artifacts used by `/predict`
- `prediction_output.csv` — output produced by `/predict` (local filesystem)

---

## 5) System architecture (how it works)

### 5.1 High-level workflow

1. **Training**: MongoDB → ingestion → validation → transformation → training → artifacts → S3 + MLflow
2. **Inference**: User uploads CSV → load `final_model/*` → predict → save output CSV → return summary

### 5.2 Architecture diagram

```mermaid
flowchart TD
  A[MongoDB: BHOOPAL_DB / NetworkData] --> B[Data Ingestion]
  B --> C[Train/Test CSV in artifact/<ts>/data_ingestion]
  C --> D[Data Validation]
  D --> E[Drift report: artifact/<ts>/data_validation/drift_report/report.yaml]
  D --> F[Data Transformation]
  F --> G[Transformed arrays: train.npy/test.npy]
  F --> H[Preprocessor: artifact/<ts>/.../preprocessor.pkl]
  F --> HM[final_model/preprocessor.pkl]
  G --> I[Model Trainer]
  I --> J[Trained NetworkModel: artifact/<ts>/model_trainer/.../model.pkl]
  I --> KM[final_model/model.pkl]
  J --> L[saved_models/<ts>/model.pkl]
  D --> S3[(S3 bucket)]
  L --> S3

  subgraph API[FastAPI Service]
    T[GET /train] -->|runs TrainingPipeline| B
    P[POST /predict] -->|load final_model/*.pkl| KM
    P --> O[prediction_output.csv]
  end
```

---

## 6) Training pipeline (step-by-step)

The training pipeline is implemented in:
- `networksecurity/pipeline/training_pipeline.py`

It uses config and constants:
- `networksecurity/entity/config_entity.py`
- `networksecurity/constants/training_pipeline/__init__.py`

### 6.1 Pipeline orchestration: `TrainingPipeline.run_pipeline()`
The pipeline runs in this order:
1. **Data ingestion** (`DataIngestion`)
2. **Data validation** (`DataValidation`)
3. **Data transformation** (`DataTransformation`)
4. **Model training** (`ModelTrainer`)
5. Copy trained model into `saved_models/<timestamp>/model.pkl`
6. Sync `artifact/` and `saved_models/` to S3

### 6.2 Data ingestion
- File: `networksecurity/components/data_ingest.py`

What it does:
- Connects to MongoDB using `MONGO_DB_URL` (or `MONGODB_KEY`).
- Reads the configured collection into a DataFrame.
- Removes MongoDB `_id` column.
- Replaces string `"na"` with `NaN`.
- Writes a feature store CSV and splits into train/test CSV.

Why:
- Makes raw DB data reproducible and traceable as a static dataset for training.

### 6.3 Data validation
- File: `networksecurity/components/data_validation.py`

What it does:
- Loads schema from `data_schema/schema.yaml`.
- Validates number of columns matches schema.
- Performs drift detection using KS test (`scipy.stats.ks_2samp`).
- Writes a drift report to YAML.

Why:
- Prevents training on unexpected feature layouts.
- Drift report helps identify distribution changes.

Note:
- The code writes validated train/test CSV files to the `valid_data` folder, and also returns a `DataValidationArtifact`.

### 6.4 Data transformation
- File: `networksecurity/components/data_transformation.py`

What it does:
- Splits features and target (`Result`).
- Maps target `-1 → 0`.
- Uses a `KNNImputer` wrapped in a scikit-learn `Pipeline`.
- Transforms train/test features, then concatenates target back into arrays.
- Saves `.npy` arrays.
- Saves the preprocessor:
  - to the pipeline artifact directory
  - and to `final_model/preprocessor.pkl` for inference

Why:
- Simple, robust missing-value handling.
- Keeps a saved preprocessor consistent between training and inference.

### 6.5 Model training
- File: `networksecurity/components/model_trainer.py`

What it does:
- Trains multiple candidate models (RF, GB, Logistic Regression, AdaBoost, etc.).
- Uses `evaluate_models()` to select the best model by **F1 score**.
- Logs metrics and model to MLflow (DagsHub).
- Saves:
  - a `NetworkModel` object (preprocessor + estimator) to the pipeline artifact path
  - `final_model/model.pkl` (estimator) for inference

Why:
- Selecting by F1 is common for imbalanced classification.
- MLflow tracking provides reproducibility and comparison between models/runs.

---

## 7) Inference service (FastAPI)

### 7.1 Endpoints

#### `GET /`
- Redirects to `/docs`

#### `GET /train`
- Runs the full training pipeline.
- If MongoDB env is missing, returns `400` with a message.

#### `POST /predict`
- Upload a CSV file (multipart form field name: `file`).
- Reads CSV, drops label column if present.
- Loads `final_model/preprocessor.pkl` and `final_model/model.pkl`.
- Computes predictions.
- Writes `prediction_output.csv` and returns a **small JSON summary**.

### 7.2 Why `/predict` returns a small JSON
Large CSVs converted to JSON can make Swagger UI (and browsers) unresponsive.

Therefore `/predict` returns:
- number of rows
- output file path
- a short preview of predictions

The full output is saved to `prediction_output.csv`.

### 7.3 Optional HTML response
If the request includes `Accept: text/html`, `/predict` can return an HTML page using:
- `templates/prediction.html`

This is intended for browser viewing, not for Swagger.

---

## 8) Artifacts, files, and what they mean

### 8.1 `artifact/<timestamp>/...`
Generated every time training runs. It includes:
- ingested feature store, train/test CSV
- drift report YAML
- transformed arrays and objects
- trained model file

### 8.2 `saved_models/<timestamp>/model.pkl`
Timestamped copy of the trained `NetworkModel` bundle.

### 8.3 `final_model/`
The inference service loads these files:
- `final_model/preprocessor.pkl`
- `final_model/model.pkl`

This avoids needing to rebuild/retrain on every service start.

### 8.4 `prediction_output.csv`
Created after `/predict`. Includes the original features plus a `prediction` column.

---

## 9) Experiment tracking (MLflow + DagsHub)

Tracking is configured in `networksecurity/components/model_trainer.py`.

Environment variables used:
- `DAGSHUB_REPO_OWNER` (default `maninampally`)
- `DAGSHUB_REPO_NAME` (default `network-security`)
- `DAGSHUB_USERNAME`
- `DAGSHUB_TOKEN`
- `MLFLOW_EXPERIMENT_NAME` (default `network-security`)

Metrics logged:
- F1 score
- Precision
- Recall

---

## 10) AWS and artifact synchronization

### 10.1 S3 bucket
The bucket name is defined in constants:
- `TRAINING_BUCKET_NAME = "networksecurity9908"`

### 10.2 Sync method
Sync is done using `aws s3 sync` via `os.system()`:
- `networksecurity/cloud/s3_syncer.py`

Docker installs AWS CLI so this works in-container.

---

## 11) Deployment and CI/CD

### 11.1 Docker runtime
- File: `Dockerfile`
- Exposes port `8080`
- Command:
  - `uvicorn app:app --host 0.0.0.0 --port 8080`

### 11.2 GitHub Actions
- File: `.github/workflows/main.yml`

Jobs:
1. **Continuous Integration** (currently placeholder steps)
2. **Continuous Delivery**: build Docker image and push to ECR
3. **Continuous Deployment**: run on EC2 self-hosted runner
   - pull latest image
   - stop old container
   - run new container on port 8080
   - pass AWS + Mongo env vars from GitHub Secrets

Required secrets (typical):
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_ECR_LOGIN_URI`
- `ECR_REPOSITORY_NAME` (or `AWS_ECR_REPOSITORY_NAME`)
- `AWS_REGION` (or repo variable)
- `MONGO_DB_URL` (recommended) and/or `MONGODB_KEY`

---

## 12) How to run and test (local)

### 12.1 Setup
```powershell
cd C:\Users\bhoop\Desktop\network

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

Create `.env` locally using `.env.example` as reference.

Important `.env` format:
- Use `MONGO_DB_URL=mongodb+srv://...` (no spaces, no quotes).

### 12.2 Start API
```powershell
python -m uvicorn app:app --reload --host 127.0.0.1 --port 8080
```

Open:
- `http://127.0.0.1:8080/docs`

### 12.3 Train
Use Swagger:
- `GET /train`

### 12.4 Predict
Use Swagger:
- `POST /predict` upload `Network_Data/phisingData.csv`

Or Python:
```powershell
.\.venv\Scripts\python -c "import requests; f=open('Network_Data/phisingData.csv','rb'); r=requests.post('http://127.0.0.1:8080/predict', files={'file': f}); print(r.status_code); print(r.json())"
```

Output:
- `prediction_output.csv` for full results.

---

## 13) Security and secret management

### 13.1 Use `.env` vs `.env.example`
- `.env` contains real secrets and must stay local only.
- `.env.example` is a safe template committed to the repo.

### 13.2 GitHub Secrets
For deployment, store secrets in GitHub Actions Secrets (not in the repo).

### 13.3 Credential rotation
If any credentials were exposed at any point, rotate them and update:
- local `.env`
- GitHub Secrets

---

## 14) Troubleshooting guide

### 14.1 Swagger UI freezes on `/predict`
Cause: returning massive JSON for large CSVs.
Fix: `/predict` returns a small JSON summary and saves the full CSV output to disk.

### 14.2 `/train` returns 400 / 500 in deployment
Cause: Mongo env var missing in the deployed container.
Fix: set GitHub Secret `MONGO_DB_URL` and ensure workflow passes it to `docker run`.

### 14.3 Template errors (`table.html` / `prediction.html`)
Cause: missing template file or mismatched variable name.
Fix: templates expect `table_html`.

---

## 15) Limitations and future improvements (optional)
- Add real unit/integration tests to CI.
- Replace `os.system("aws s3 sync ...")` with `boto3` for better error handling.
- Add endpoint to download prediction output CSV from the server (useful on EC2).
- Improve validation artifact paths to reference validated file outputs.

---

## Appendix A — Configuration reference (constants)
Key constants are defined in:
- `networksecurity/constants/training_pipeline/__init__.py`

Highlights:
- Target column: `Result`
- Artifact root: `artifact/`
- Saved model root: `saved_models/`
- S3 bucket: `networksecurity9908`

## Appendix B — API reference

### `GET /train`
- Runs the pipeline. Requires MongoDB env.

### `POST /predict`
- Form-data: `file` = CSV.
- Returns JSON summary and writes `prediction_output.csv`.


---

## 4) End-to-end system flow

### 4.1 Training flow (high-level)
1. **Ingest** training data from MongoDB (`NetworkData` collection)
2. **Validate**: schema column count check + drift report
3. **Transform**: KNN imputation (handles missing values)
4. **Train**: tries multiple models + optional GridSearch, picks best by F1
5. **Track**: logs metrics + model to MLflow (DagsHub)
6. **Persist artifacts** locally and sync to S3

### 4.2 Prediction flow (high-level)
1. User uploads a CSV to `/predict`
2. Service drops label column if present (`Result`, etc.)
3. Loads `final_model/preprocessor.pkl` + `final_model/model.pkl`
4. Runs prediction and writes `prediction_output.csv`
5. Returns a lightweight JSON response (to avoid Swagger UI freezing)

---

## 5) Training pipeline implementation details

### 5.1 Orchestration: `TrainingPipeline`
- File: `networksecurity/pipeline/training_pipeline.py`
- Entry point: `TrainingPipeline().run_pipeline()`

Pipeline steps:
- `start_training_pipeline()` → Data ingestion
- `start_data_validation()` → Data validation
- `start_data_transformation()` → Feature transformation
- `start_model_trainer()` → Model training + MLflow logging
- Copy the trained model into a timestamped `saved_models/<timestamp>/model.pkl`
- Sync:
  - `artifact/<timestamp>/...` to S3 as `artifact/<timestamp>`
  - `saved_models/<timestamp>/...` to S3 as `saved_model/<timestamp>`

### 5.2 Config objects
- File: `networksecurity/entity/config_entity.py`
- These define where outputs go (under `artifact/<timestamp>/...`), and expected defaults.

### 5.3 Ingestion
- File: `networksecurity/components/data_ingest.py`
- Reads MongoDB records into a DataFrame and writes:
  - feature store CSV
  - train/test CSV split

**MongoDB env required**:
- `MONGO_DB_URL` (preferred) or `MONGODB_KEY`

### 5.4 Validation
- File: `networksecurity/components/data_validation.py`

Validation does:
- Column count check vs `data_schema/schema.yaml`
- Drift detection using KS test (`scipy.stats.ks_2samp`)
- Writes drift report to YAML: `artifact/<timestamp>/data_validation/drift_report/report.yaml`

### 5.5 Transformation
- File: `networksecurity/components/data_transformation.py`

Transformation does:
- Splits features/target (`Result`)
- Applies a `Pipeline([('imputer', KNNImputer(...))])`
- Saves transformed arrays as `.npy`
- Saves preprocessor pickle and also writes `final_model/preprocessor.pkl`

### 5.6 Model training
- File: `networksecurity/components/model_trainer.py`

Training does:
- Evaluates models (RandomForest, GradientBoosting, LogisticRegression, AdaBoost, etc.)
- Selects best by F1 score
- Logs metrics to MLflow and optionally logs the model
- Saves:
  - A `NetworkModel` bundle to `artifact/<timestamp>/model_trainer/.../model.pkl`
  - `final_model/model.pkl` for inference

### 5.7 MLflow tracking (DagsHub)
Environment variables used:
- `DAGSHUB_REPO_OWNER` (default: `maninampally`)
- `DAGSHUB_REPO_NAME` (default: `network-security`)
- `DAGSHUB_USERNAME`
- `DAGSHUB_TOKEN`
- `MLFLOW_EXPERIMENT_NAME` (default: `network-security`)

---

## 6) FastAPI service

### 6.1 Endpoints

#### `GET /`
- Redirects to `/docs`

#### `GET /train`
- Runs `TrainingPipeline().run_pipeline()`
- If MongoDB env is missing, returns HTTP 400 with a clear message.

#### `POST /predict`
- Expects multipart form upload: `file` (CSV)
- Behavior:
  - Reads CSV into pandas
  - Drops target/label columns if present
  - Loads `final_model/preprocessor.pkl` and `final_model/model.pkl`
  - Creates a `NetworkModel` and runs `.predict()`
  - Writes `prediction_output.csv`
  - Returns small JSON summary (`rows`, `output_file`, preview predictions)

### 6.2 HTML vs JSON output
- Default: JSON (best for Swagger and API clients)
- If a browser explicitly requests HTML (`Accept: text/html`) and template exists, it returns `templates/prediction.html` containing a preview table.

Templates:
- `templates/prediction.html`
- `templates/table.html` (helper template, optional)

---

## 7) Artifacts and outputs

### Local artifacts
- `artifact/<timestamp>/...` contains ingestion, validation, transformation, and trainer outputs.

### Model outputs
- `saved_models/<timestamp>/model.pkl` — timestamped saved model
- `final_model/model.pkl` — inference-time model
- `final_model/preprocessor.pkl` — inference-time preprocessor

### Prediction output
- `prediction_output.csv` — generated after calling `/predict`

---

## 8) Deployment and CI/CD

### 8.1 Docker
- File: `Dockerfile`
- Exposes port `8080`
- Runs: `uvicorn app:app --host 0.0.0.0 --port 8080`
- Installs `awscli` to support S3 sync via shell (`aws s3 sync`).

### 8.2 GitHub Actions
- File: `.github/workflows/main.yml`

Jobs:
1. **Continuous Integration** (placeholder lint/test steps)
2. **Continuous Delivery**
   - Builds Docker image and pushes to ECR (`:latest`)
3. **Continuous Deployment**
   - Runs on self-hosted EC2 runner
   - Pulls `latest`
   - Runs container exposing `8080:8080`
   - Passes AWS creds and MongoDB env vars from GitHub Secrets

Required GitHub secrets (typical):
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_ECR_LOGIN_URI`
- `ECR_REPOSITORY_NAME` (or `AWS_ECR_REPOSITORY_NAME`)
- `AWS_REGION` (or repo variable)
- `MONGO_DB_URL` (recommended) and/or `MONGODB_KEY`

---

## 9) Local run instructions (Windows)

```powershell
cd C:\Users\bhoop\Desktop\network

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

# ensure .env has MONGO_DB_URL=... (no quotes, no spaces)
python -m uvicorn app:app --reload --host 127.0.0.1 --port 8080
```

Open:
- `http://127.0.0.1:8080/docs`

---

## 10) Security and secrets

### Do
- Keep `.env` local only (never commit it)
- Store secrets in GitHub Secrets for CI/CD
- Rotate any leaked credentials immediately

### Don’t
- Hardcode MongoDB/AWS credentials in `.py` files
- Print connection strings in logs

---

## 11) Known limitations / improvement ideas
(These are optional; project works without them.)

- **Unit tests are placeholders** in CI. Add real tests for ingestion, validation, and `/predict`.
- **S3 sync uses `os.system`**. A safer approach is using `boto3` with proper error handling.
- **Validation artifact paths**: validation writes valid files, but artifact currently points to ingestion paths. If you want strict “validated data only”, update `DataValidationArtifact` to return the validated file paths.
- **Prediction output on EC2**: the CSV is written inside the container filesystem. Add a download endpoint or upload predictions to S3 if needed.

---

## 12) Architecture diagram (Mermaid)

```mermaid
flowchart TD
  A[MongoDB: NetworkData] -->|DataIngestion| B[artifact/<ts>/data_ingestion]
  B -->|train/test CSV| C[DataValidation]
  C -->|drift report YAML| D[artifact/<ts>/data_validation]
  C --> E[DataTransformation]
  E -->|preprocessor.pkl + arrays| F[artifact/<ts>/data_transformation]
  E -->|preprocessor.pkl| FM[final_model/preprocessor.pkl]
  F --> G[ModelTrainer]
  G -->|model.pkl| H[artifact/<ts>/model_trainer]
  G -->|model.pkl| FM2[final_model/model.pkl]
  H --> I[saved_models/<ts>/model.pkl]
  D -->|sync| S3[(S3 bucket)]
  I -->|sync| S3

  subgraph API[FastAPI app.py]
    P[/POST /predict/] -->|load final_model/*.pkl| FM
    P --> O[prediction_output.csv]
    T[/GET /train/] -->|runs TrainingPipeline| B
  end
```
