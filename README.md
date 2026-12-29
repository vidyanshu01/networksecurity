# NetworkSecurity — Real-World Phishing URL Detection System

[![Live Demo](https://img.shields.io/badge/Live%20Demo-EC2%20%3A8080-10b981?style=for-the-badge)](http://3.108.252.249:8080)
[![API Docs](https://img.shields.io/badge/API%20Docs-Swagger%20UI-3b82f6?style=for-the-badge)](http://3.108.252.249:8080/docs)
[![MLflow](https://img.shields.io/badge/MLflow-DagsHub%20Experiments-f59e0b?style=for-the-badge)](https://dagshub.com/vidyanshu01/networksecurity.mlflow/#/experiments/1)

- **Live Threat Scanner UI:** http://3.108.252.249:8080
- **Interactive Swagger API Docs:** http://3.108.252.249:8080/docs
- **DagsHub MLflow Experiments:** https://dagshub.com/vidyanshu01/networksecurity.mlflow/#/experiments/1

An end-to-end Machine Learning & MLOps system for **real-world phishing URL detection**, featuring a modular 4-stage training pipeline, automated data validation and drift reporting, real-time lexical/structural URL feature extraction, live DNS/SSL/HTTP threat intelligence checks, batch CSV scoring, and a FastAPI web UI & REST API.

---

## Table of Contents

- [1. Project Overview](#1-project-overview)
- [2. Problem Statement](#2-problem-statement)
- [3. Our Solution](#3-our-solution)
- [4. Real-World Dataset & Extracted Features](#4-real-world-dataset--extracted-features)
- [5. Project Structure](#5-project-structure)
- [6. Workflow & Pipeline Architecture](#6-workflow--pipeline-architecture)
- [7. Setup & Environment Configuration](#7-setup--environment-configuration)
- [8. Quick Start Guide](#8-quick-start-guide)
- [9. API Endpoints Reference](#9-api-endpoints-reference)
- [10. Testing & Verification](#10-testing--verification)
- [11. How to Deploy (Cloud & Production)](#11-how-to-deploy-cloud--production)
- [12. How to Showcase to a Recruiter](#12-how-to-showcase-to-a-recruiter)
- [13. Author](#13-author)

---

## 1. Project Overview

**NetworkSecurity** detects whether any given URL (or batch of URLs in a CSV) is **Legitimate (`0`)** or **Phishing (`1`)** with a calibrated phishing risk probability, severity level (`Low`, `Moderate`, `Medium`, `High`, `Critical`), human-readable threat signals, and optional live network inspection.

**Core Capabilities:**
- **Real-Time Single URL Scanner (`POST /predict-url` & Web UI `/`):** Paste any URL (`https://...` or domain/path) and get instant classification, risk probability, lexical threat reasons, and live DNS, SSL/TLS, cross-domain redirect, and password-form checks.
- **Batch CSV Scoring (`POST /predict`):** Upload either a raw CSV containing a `URL` / `url` column or a pre-extracted feature CSV (like `sample_data/sample_urls.csv`), producing predictions saved to `prediction_output/predictions.csv` and rendered in an HTML table.
- **Automated 4-Stage ML Pipeline (`GET /train` or `TrainingPipeline`):** Runs `DataIngestion` → `DataValidation` → `DataTransformation` → `ModelTrainer` → optional `S3Sync`, with automatic local fallbacks if MongoDB, DagsHub/MLflow, or AWS S3 are offline or unconfigured.

---

## 2. Problem Statement

Classic academic phishing-detection projects (such as those built on the 2015 UCI Phishing Websites `-1/0/1` dataset) suffer from several critical real-world limitations:

1. **Unusable Raw Inputs in Production:** Legacy datasets store 30 manually pre-encoded `-1 / 0 / 1` integers rather than real URLs. An end user or security tool has a **URL** (e.g., `http://paypal-verify-account.xyz/login.php`), not 30 pre-computed categorical codes.
2. **Dead / Unreliable External Dependencies:** Features like Alexa `web_traffic` (shut down in 2022) or third-party `Page_Rank` / `Google_Index` lookups cannot be computed reliably or quickly in real time.
3. **Train-Serving Skew & Dataset Bias:**
   - Modern URL datasets containing only root domains for legitimate sites (e.g., `https://example.com` with path length `0`) cause models to falsely flag normal legitimate URLs with paths (e.g., `https://www.python.org/downloads/` or `https://github.com/fastapi/fastapi`) as phishing.
   - Older datasets where benign URLs omit `http://`/`https://` create scheme-based artifacts.
4. **Hard Failures on External Infrastructure:** Tight coupling to remote MongoDB, DagsHub, or AWS S3 causes crashes during local development or offline execution, and bugs like `.limit(100)` ingestion, regression `r2_score` model selection on classification tasks, or deprecated scikit-learn hyperparameters break training.

---

## 3. Our Solution

Without changing the standard 4-stage pipeline architecture or FastAPI workflow, this project solves every real-world gap above:

1. **Unified Feature Extractor (`URLFeatureExtractor`):**
   - Extracts **38 deterministic, zero-latency lexical and structural URL features** used identically during **dataset generation, training, batch scoring, and real-time inference** — guaranteeing zero train-serving skew.
   - Adds **optional live network intelligence** (`inspect_live_url`) at prediction time (DNS lookup, TLS/SSL certificate validity & issuer, cross-domain redirect check, and HTML password-input detection) with strict timeouts (`3.0s`) and graceful offline fallback.
2. **Debiased Real-World Dataset (`dataset/phishing_urls.csv`):**
   - Curated **19,997 real-world URLs** (`9,997` phishing + `10,000` legitimate, balanced across root domains, deep paths, query parameters, `http://`, `https://`, brand-owned auth paths, free-hosting/DDNS abuse, IP hosts, and suspicious TLDs) combined from the UCI **PhiUSIIL Phishing URL Dataset** and **`malicious_phish.csv`**.
3. **Fixed & Resilient Pipeline Components:**
   - Removed the `.limit(100)` truncation in `DataIngestion`, added stratified train/test splitting, and added automatic fallback to `dataset/phishing_urls.csv` if MongoDB is unavailable.
   - Fixed `DataValidation` column checking against `schema.yaml["columns"]` and restricted KS drift tests to `numerical_columns`.
   - Switched `evaluate_models` in `utils.py` to classification **`f1_score`** (replacing `r2_score`), fixed deprecated `GradientBoostingClassifier` parameters, made `save_object` atomic for Windows reliability, and added local MLflow (`file:./mlruns`) and S3 skip fallbacks.
4. **Production-Ready Web UI & API:**
   - Upgraded `app.py` with a modern dark-themed URL Threat Scanner UI (`templates/index.html`), JSON API (`POST /predict-url`), dual-format CSV batch prediction (`POST /predict` via `BatchPredictionPipeline`), and health monitoring (`GET /health`).

---

## 4. Real-World Dataset & Extracted Features

### Dataset Summary (`dataset/phishing_urls.csv`)

| Property | Value |
| :--- | :--- |
| **Primary Dataset File** | `dataset/phishing_urls.csv` |
| **Sample Inference File** | `sample_data/sample_urls.csv` (`10` rows × `39` columns, no `Result` column) |
| **Total Rows & Columns** | `19,997` unique URLs × `40` columns (`URL` + `38` numeric features + `Result`) |
| **Missing Values** | `0` nulls |
| **Train / Test Split** | `80% / 20%` stratified split (`15,997` train / `4,000` test) |
| **Target (`Result`)** | `0` = **Legitimate** (`10,000` rows, `50.01%`) · `1` = **Phishing** (`9,997` rows, `49.99%`) |

### Data Sources & Anti-Bias Curation

The dataset was curated by combining two complementary real-world phishing URL sources and extracting all features through `URLFeatureExtractor`:

1. **UCI PhiUSIIL Phishing URL Dataset (UCI #967):** Provides modern `https://` legitimate root domains and contemporary phishing URLs abusing free-hosting/cloud platforms (`firebaseapp.com`, `web.app`, `000webhostapp.com`, `ipfs.io`, `weeblysite.com`), URL shorteners, and high-risk TLDs.
2. **`malicious_phish.csv` (ISCX-URL-2016 / PhishTank / OpenPhish):** Provides path-rich and query-rich benign URLs (blogs, documentation, developer platforms, legitimate login/account pages) alongside credential-harvesting phishing URLs.

**Class & Structure Breakdown (`dataset/phishing_urls.csv`):**

| Class (`Result`) | Total Rows | HTTPS (`is_https = 1`) | HTTP (`is_https = 0`) | With URL Path (`path_depth > 0`) | Root Domain Only (`path_depth = 0`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Legitimate (`0`)** | `10,000` | `8,200` | `1,800` | `7,883` | `2,117` |
| **Phishing (`1`)** | `9,997` | `3,710` | `6,287` | `5,813` | `4,184` |

> **Why this balance matters:** Balancing both classes across `http://` / `https://` and root / deep-path URLs prevents the classifier from falsely flagging normal legitimate pages with paths (such as `https://www.python.org/downloads/` or `https://github.com/fastapi/fastapi`) as phishing.

**Example Records:**
- **Legitimate (`0`):** `https://medium.com/cuepoint/gettin-kinda-hectic-snap-and-chill-rob-g-s-epic-power-struggle-cc545a1b2fce`
- **Phishing (`1`):** `http://www.bluebelluk.com/FACEBOOK/1e6370fc990575c97447a0189737488c30ef30b64204a3088a26bc2e6ecf7602/...`, `https://ipfs.io/ipfs/qmyx8rvrjqa3xe8szckxdc7hefpkkcb4a5vk7fxt1ftkk9`

### 38 Real-Time Features (`URLFeatureExtractor.FEATURE_COLUMNS`)

| Category | Features |
| :--- | :--- |
| **Lengths & Structure** | `url_length`, `hostname_length`, `path_length`, `query_length`, `num_subdomains`, `path_depth`, `tld_length` |
| **Character & Delimiter Counts** | `num_dots`, `num_hyphens`, `num_underscores`, `num_slashes`, `num_question_marks`, `num_equal_signs`, `num_at_symbols`, `num_ampersands`, `num_percent`, `num_digits` |
| **Ratios & Host Counts** | `digit_ratio`, `letter_ratio`, `special_char_ratio`, `hostname_digit_count`, `hostname_hyphen_count` |
| **Protocol & Network Flags** | `has_ip_address`, `is_https`, `has_non_standard_port`, `has_double_slash_redirect`, `has_http_in_hostname_or_path`, `has_punycode` |
| **Threat & Brand Signals** | `is_shortened_url`, `is_free_hosting_or_ddns`, `suspicious_tld`, `suspicious_keywords_count`, `has_brand_impersonation`, `is_official_brand_domain` |
| **Obfuscation & Entropy** | `url_entropy`, `hostname_entropy`, `max_token_length_in_hostname`, `max_token_length_in_path` |

---

## 5. Project Structure

```text
NetworkSecuritys/
├── app.py                                      # FastAPI server, web UI routes, /predict-url, /predict, /train, /health
├── upload_dataset_to_mongodb.py                # Standalone script to seed MongoDB from dataset/phishing_urls.csv
├── setup.py                                    # Python package configuration (NetworkSecuritys)
├── requirements.txt                            # Project dependencies
├── Dockerfile                                  # Multi-stage Docker build for production containerization
├── README.md                                   # Complete project documentation
├── .env                                        # Local environment variables (MONGO_DB_URL, etc.)
├── .github/
│   └── workflows/
│       └── main.yml                            # GitHub Actions CI/CD workflow (AWS ECR + EC2)
├── data_schema/
│   └── schema.yaml                             # Expected column types & numerical_columns for DataValidation
├── dataset/
│   └── phishing_urls.csv                       # Curated 19,997-URL real-world dataset (URL + 38 features + Result)
├── sample_data/
│   └── sample_urls.csv                         # Sample URLs + extracted features for quick batch prediction tests
├── final_model/
│   ├── preprocessor.pkl                        # Latest fitted KNNImputer preprocessing pipeline
│   └── model.pkl                               # Latest best trained classifier (e.g., RandomForestClassifier)
├── prediction_output/
│   └── predictions.csv                         # Saved batch prediction results from /predict
├── artifacts/                                  # Timestamped pipeline artifacts (ingestion, validation, transformation, model)
├── logs/                                       # Timestamped execution logs
├── templates/
│   ├── index.html                              # Real-time Phishing URL Scanner & CSV upload Web UI
│   └── prediction_results.html                 # HTML table view for batch CSV predictions
├── tests/
│   └── test_pipeline_and_app.py                # Pytest suite verifying schema, extractor, API endpoints & CSV formats
└── networksecurity/
    ├── cloud/
    │   └── s3_syncer.py                        # AWS S3 folder sync with graceful local skip
    ├── components/
    │   ├── data_ingestion.py                   # MongoDB export with local CSV fallback & stratified train/test split
    │   ├── data_validation.py                  # Schema verification & KS-test data drift report generation
    │   ├── data_transformation.py              # Feature alignment / extraction + KNNImputer pipeline
    │   └── model_trainer.py                    # GridSearchCV training, F1 selection, MLflow logging & model export
    ├── constant/
    │   └── training_pipeline/__init__.py       # Centralized paths, hyperparameters, DB/collection & threshold constants
    ├── entity/
    │   ├── config_entity.py                    # Dataclass/class configs for all pipeline stages
    │   └── artifact_entity.py                  # Typed artifact outputs passed between pipeline stages
    ├── exception/
    │   └── exception.py                        # Custom NetworkSecurityException with file & line context
    ├── logging/
    │   └── logger.py                           # Timestamped file logging setup
    ├── pipeline/
    │   ├── training_pipeline.py                # TrainingPipeline (with TraningPipeline alias) orchestrator
    │   └── batch_prediction.py                 # BatchPredictionPipeline for dataframe / CSV scoring
    ├── services/
    │   └── url_feature_extractor.py            # URLFeatureExtractor (38 features + explanations + live DNS/SSL/HTTP checks)
    └── utils/
        ├── main_utils/utils.py                 # YAML I/O, numpy I/O, atomic pickle save/load, GridSearchCV F1 evaluator
        └── ml_utils/
            ├── metric/classification_metric.py # F1, Precision, Recall metric computation
            └── model/estimator.py              # NetworkModel wrapper (auto-aligns feature or raw URL DataFrames)
```

---

## 6. Workflow & Pipeline Architecture

The training and inference architecture keeps the original 4-stage MLOps pipeline untouched while enabling seamless real-world usage:

```mermaid
flowchart LR
    A["dataset/phishing_urls.csv<br/>(or MongoDB Atlas)"] --> B["1. DataIngestion<br/>Export + Stratified 80/20 Split"]
    B --> C["2. DataValidation<br/>Schema Check + KS Drift Report"]
    C --> D["3. DataTransformation<br/>URL Feature Alignment + KNNImputer"]
    D --> E["4. ModelTrainer<br/>GridSearchCV (F1) + MLflow"]
    E --> F["final_model/<br/>preprocessor.pkl + model.pkl"]
    E --> G["S3Sync (Optional)<br/>Sync artifacts & models to S3"]

    U["Live URL or Raw/Feature CSV"] --> H["URLFeatureExtractor<br/>38 Features + Live DNS/SSL/HTTP"]
    F --> I["NetworkModel<br/>/predict-url & /predict"]
    H --> I
    I --> J["Verdict, Risk Score & Signals<br/>(+ prediction_output/predictions.csv)"]
```

### How Each Stage Works

1. **Optional MongoDB Seeding (`upload_dataset_to_mongodb.py`):**
   - Reads `dataset/phishing_urls.csv`, converts rows to JSON records (`NetworkData_Extract.csv_to_json_convertor`), and inserts them into MongoDB (`VIDYANSHU.NetworkData`) in batches of `2,000`.
2. **Stage 1 — Data Ingestion (`DataIngestion`):**
   - Queries MongoDB (`collection.find()`) with a 5-second timeout. If `MONGO_DB_URL` is missing, `pymongo` is not installed, or MongoDB is unreachable/empty, it automatically falls back to `dataset/phishing_urls.csv`.
   - Saves raw data to `artifacts/<timestamp>/data_ingestion/feature_store/phishing_urls.csv` and performs a stratified `80/20` split (`random_state=42`) into `train.csv` and `test.csv`.
3. **Stage 2 — Data Validation (`DataValidation`):**
   - Validates exact column count (`40`) and column names against `data_schema/schema.yaml`.
   - Runs two-sample Kolmogorov-Smirnov (`ks_2samp`, threshold `0.05`) drift detection across all `numerical_columns`, writing `drift_report/report.yaml` and validated `train.csv` / `test.csv`.
4. **Stage 3 — Data Transformation (`DataTransformation`):**
   - Extracts or aligns the 38 canonical `URLFeatureExtractor.FEATURE_COLUMNS` (supporting both pre-extracted feature CSVs and raw `URL` CSVs) and maps `Result` (`-1` → `0` if needed).
   - Fits `Pipeline([("imputer", KNNImputer(n_neighbors=3, weights="uniform"))])` on training features, saves `train.npy`, `test.npy`, `preprocessing.pkl`, and exports `final_model/preprocessor.pkl`.
5. **Stage 4 — Model Trainer (`ModelTrainer`):**
   - Evaluates **Random Forest**, **Decision Tree**, **Gradient Boosting**, **Logistic Regression**, and **AdaBoost** via 3-fold `GridSearchCV` scored on **`f1`**.
   - Selects the highest-F1 model, verifies it meets `MODEL_TRAINER_EXCEPTED_SCORE` (`0.6`), logs parameters/metrics to DagsHub MLflow (or falls back to local `./mlruns` if unconfigured), and saves `NetworkModel` + `final_model/model.pkl`.
6. **Stage 5 — Cloud Sync (`S3Sync`):**
   - Syncs `artifacts/<timestamp>` and `final_model/` to `s3://networksecurity-vidyanshu/...` when `aws` CLI and credentials exist, or logs a warning and skips cleanly.
7. **Inference (`app.py` & `BatchPredictionPipeline`):**
   - **Single URL (`POST /predict-url`):** Normalizes URL → extracts 38 features → predicts label (`0`/`1`) and `phishing_probability` → generates `explain_features` signals → optionally runs `inspect_live_url` (DNS, SSL/TLS, HTTP redirects, password form check).
   - **Batch CSV (`POST /predict`):** Accepts either a CSV with a `URL`/`url` column or pre-extracted features, runs `BatchPredictionPipeline.predict_dataframe`, saves `prediction_output/predictions.csv`, and displays `templates/prediction_results.html`.

---

## 7. Setup & Environment Configuration

### Prerequisites
- Python **3.10+** (tested on Python 3.14)
- `pip`
- *(Optional)* MongoDB Atlas URI, DagsHub token, and AWS CLI + credentials for remote cloud integrations

### Installation

1. **Clone the repository and navigate into it:**
   ```bash
   git clone <your-repo-url>
   cd NetworkSecuritys
   ```

2. **Create and activate a virtual environment (recommended):**
   ```bash
   # Windows (PowerShell)
   python -m venv venv
   .\venv\Scripts\Activate.ps1

   # Linux / macOS
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure `.env` (optional for local-only runs, required for cloud integrations):**
   Create a `.env` file in the project root:
   ```env
   MONGO_DB_URL=mongodb+srv://<username>:<password>@<cluster-url>/?retryWrites=true&w=majority
   DAGSHUB_USER_TOKEN=<your_dagshub_token>
   MLFLOW_TRACKING_URI=https://dagshub.com/<owner>/<repo>.mlflow
   AWS_ACCESS_KEY_ID=<your_aws_access_key>
   AWS_SECRET_ACCESS_KEY=<your_aws_secret_key>
   AWS_REGION=ap-south-1
   ECR_REPOSITORY_NAME=network-security
   # Optional: override default S3 bucket name (defaults to networksecurity-vidyanshu)
   # AWS_S3_BUCKET_NAME=<your-existing-s3-bucket>
   ```
   > **Note:** If `.env` is empty or omitted, the pipeline runs fully locally using `dataset/phishing_urls.csv` and local `./mlruns` & `final_model/` artifacts. Never commit `.env` to Git (`.env` is listed in `.gitignore`).

---

## 8. Quick Start Guide

### Step 1: *(Optional)* Seed MongoDB
If you configured `MONGO_DB_URL` and want to store the dataset in MongoDB:
```bash
python upload_dataset_to_mongodb.py
```

### Step 2: Run the Training Pipeline
*(Pre-trained artifacts are already exported in `final_model/`, or retrain anytime with:)*
```bash
python -c "from networksecurity.pipeline.training_pipeline import TrainingPipeline; print(TrainingPipeline().run_pipeline())"
```

### Step 3: Start the Web Application
```bash
python app.py
```
The server starts on **`http://0.0.0.0:8080`**:
- **Web UI (URL Threat Scanner & CSV Upload):** Open [http://localhost:8080](http://localhost:8080)
- **Interactive Swagger API Docs:** Open [http://localhost:8080/docs](http://localhost:8080/docs)

### Step 4: Test via CLI (`curl`)
Scan a suspicious URL:
```bash
curl -X POST "http://localhost:8080/predict-url" \
  -H "Content-Type: application/json" \
  -d '{"url": "http://paypal-verify-account.xyz/login.php", "inspect_live": false}'
```

Batch predict a CSV file:
```bash
curl -X POST "http://localhost:8080/predict" \
  -F "file=@sample_data/sample_urls.csv"
```

---

## 9. API Endpoints Reference

| Method | Endpoint | Description | Request / Payload |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Renders the Phishing URL Threat Detector Web UI | — |
| `GET` | `/health` | Returns service health and `model_ready` status | — |
| `GET` | `/train` | Triggers `TrainingPipeline.run_pipeline()` and returns test F1/Precision/Recall | — |
| `POST` | `/predict-url` | Real-time single URL classification + threat signals + optional live DNS/SSL/HTTP checks | JSON: `{"url": "...", "inspect_live": true}` |
| `POST` | `/predict` | Batch CSV scoring (accepts raw `URL`/`url` CSV or pre-extracted feature CSV); saves `prediction_output/predictions.csv` | `multipart/form-data` (`file`) |

---

## 10. Testing & Verification

Run the automated test suite covering schema consistency, `URLFeatureExtractor` threat signals, FastAPI UI/health endpoints, `/predict-url`, and `/predict` on both CSV formats:

```bash
python -m pytest tests/test_pipeline_and_app.py -v
```

**Verified Cloud & Test Run Results:**
- **MongoDB Atlas Ingestion (`upload_dataset_to_mongodb.py` + `DataIngestion`):** Seeded and ingested **19,997 records** from `VIDYANSHU.NetworkData`.
- **Training Pipeline (`TrainingPipeline().run_pipeline()`):**
  - Selected Best Model: `RandomForestClassifier` (`n_estimators=200`, `criterion='gini'`, `max_features='sqrt'`)
  - Train Metrics: `f1_score = 0.9986`, `precision_score = 0.9995`, `recall_score = 0.9976`
  - Test Metrics: `f1_score = 0.9418`, `precision_score = 0.9529`, `recall_score = 0.9310`
  - Logged params & metrics remotely to DagsHub MLflow (`vidyanshu01/networksecurity`).
- **Live URL Inspection (`/predict-url` with `inspect_live=True`):** Verified `https://github.com/fastapi/fastapi` → `200 OK`, `Legitimate` (`phishing_probability = 0.09`), DNS resolved, valid TLS certificate (`Let's Encrypt`), HTTP `200`.
- **Pytest Suite (`tests/test_pipeline_and_app.py`):** `5 passed in 24.29s`

---

## 11. How to Deploy (Cloud & Production)

### Option A: Quick Public URL for Portfolio (Render / Railway)
Use this when you want a live HTTPS URL to put on your resume and send to recruiters in ~5 minutes:

1. Push your repository to GitHub (ensure `.env`, `artifacts/`, `logs/`, and `mlruns/` stay gitignored; commit `final_model/` or bake training into build/startup if desired — note `.gitignore` currently ignores `final_model`, so either allow `final_model/*.pkl` in Git for instant startup or trigger `/train` once after deploy).
2. Create a new **Web Service** on **Render** or **Railway** connected to your GitHub repo (Docker runtime using `Dockerfile`, or Python runtime):
   - **Start Command (Python runtime):** `uvicorn app:app --host 0.0.0.0 --port $PORT` (or `python app.py` on port `8080`).
   - **Environment Variables:** Add `MONGO_DB_URL`, `DAGSHUB_USER_TOKEN`, `MLFLOW_TRACKING_URI`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` in the platform dashboard.
3. Verify deployment by visiting `https://<your-app-url>/health` and `https://<your-app-url>/`.

### Option B: Run Locally with Docker
```bash
docker build -t networksecurity:latest .
docker run -d -p 8080:8080 --env-file .env --name networksecurity networksecurity:latest
```
Open `http://localhost:8080`.

### Option C: Production AWS Deployment (ECR + EC2 + GitHub Actions)
The repository includes `.github/workflows/main.yml` for automated CI/CD on every push to `main`:

1. **Create AWS Resources:**
   - **S3 Bucket:** Create `networksecurity-vidyanshu` in `ap-south-1` (or set `AWS_S3_BUCKET_NAME` in `.env` to an existing bucket).
   - **ECR Repository:** `network-security` in `ap-south-1` (already configured on your AWS account).
   - **EC2 Instance (Ubuntu):** Open inbound TCP ports `22` (SSH) and `8080` (FastAPI app) in the Security Group, install Docker, and register the instance as a GitHub Actions **self-hosted runner**.
2. **Configure GitHub Repository Secrets:**
   - `AWS_ACCESS_KEY_ID`
   - `AWS_SECRET_ACCESS_KEY`
   - `AWS_REGION` (`ap-south-1`)
   - `ECR_REPOSITORY_NAME` (`network-security`)
   - *(Optional for cloud ingestion/tracking inside container)* `MONGO_DB_URL`, `DAGSHUB_USER_TOKEN`, `MLFLOW_TRACKING_URI`
3. **Push to `main`:** GitHub Actions runs `pytest`, builds the Docker image, pushes it to `${{ steps.login-ecr.outputs.registry }}/${{ secrets.ECR_REPOSITORY_NAME }}:latest`, and deploys the container on EC2 (`port 8080`).

---

## 12. How to Showcase to a Recruiter

### 1. Live 2-Minute Demo Flow
1. **Start at the Web UI (`/`):**
   - Scan a legitimate URL (`https://github.com/fastapi/fastapi`) with **Live DNS/SSL/HTTP inspection** enabled → show the low risk score, valid TLS issuer, resolved IP, and HTTP `200` status.
   - Scan a phishing pattern (`http://paypal-verify-account.xyz/login.php` or `http://192.168.1.50/apple/signin/verify.html`) → show **Phishing** verdict, high risk probability, and explainable signals (`Brand impersonation`, `IP address host`, `Suspicious TLD`, `Unencrypted HTTP`).
   - Expand **"View Extracted URL Feature Vector"** to prove there is no black-box magic — 38 real-time features drive the model.
2. **Show Batch Scoring (`/predict`):**
   - Upload `sample_data/sample_urls.csv` or any raw `URL` CSV and show the batch results table + exported `prediction_output/predictions.csv`.
3. **Show MLOps & Engineering Rigor:**
   - Open **Swagger Docs (`/docs`)** to demonstrate production REST API contracts (`/predict-url`, `/predict`, `/train`, `/health`).
   - Open your **DagsHub MLflow Experiment** (`https://dagshub.com/vidyanshu01/networksecurity.mlflow`) to show tracked `f1_score`, `precision`, `recall_score`, and hyperparameters.
   - Point to **MongoDB Atlas** (`VIDYANSHU.NetworkData`) + **KS-test data drift report** (`artifacts/<timestamp>/data_validation/drift_report/report.yaml`) + **pytest suite** (`tests/test_pipeline_and_app.py`).

### 2. Key Talking Points & Resume Bullets
- **End-to-End MLOps Pipeline:** Designed and deployed a 4-stage ML pipeline (`DataIngestion` → `DataValidation` → `DataTransformation` → `ModelTrainer`) with MongoDB Atlas ingestion, KS-test drift detection, `GridSearchCV` model selection (`0.9418` test F1), DagsHub MLflow experiment tracking, and S3 artifact sync.
- **Zero Train-Serving Skew:** Replaced static academic `-1/0/1` features with a unified 38-feature real-time `URLFeatureExtractor` and curated a balanced 19,997-URL dataset, combining ML risk scoring with live DNS, TLS certificate, and HTTP redirect inspection.
- **Production API & Fault Tolerance:** Built a FastAPI + Docker service supporting single-URL JSON scoring, dual-format batch CSV inference, and automatic local fallbacks across cloud dependencies, verified with an automated `pytest` suite.

---

## 13. Author

- **Name:** Vidyanshu Kushawaha
- **Email:** vidyanshukushawaha@gmail.com
- **Package:** `NetworkSecuritys` (`v0.0.1`, defined in `setup.py`)
