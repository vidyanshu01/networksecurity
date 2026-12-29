import sys
import os
import certifi
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()
ca = certifi.where()
mongo_db_url = os.getenv("MONGO_DB_URL")

try:
    import pymongo
except ImportError:
    pymongo = None

from networksecurity.logging.logger import logging
from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.pipeline.training_pipeline import TrainingPipeline
from networksecurity.pipeline.batch_prediction import BatchPredictionPipeline
from networksecurity.services.url_feature_extractor import URLFeatureExtractor, normalize_url
from networksecurity.utils.ml_utils.model.estimator import NetworkModel
from networksecurity.utils.main_utils.utils import load_object
from networksecurity.constant.training_pipeline import (
    DATA_INGESTION_COLLECTION_NAME,
    DATA_INGESTION_DATABASE_NAME,
    PREDICTION_OUTPUT_FILE_PATH,
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, File, UploadFile, Request, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from fastapi.templating import Jinja2Templates
from uvicorn import run as app_run
import pandas as pd

client = None
database = None
collection = None
if mongo_db_url and pymongo is not None:
    try:
        client_kwargs = {"serverSelectionTimeoutMS": 3000}
        if "mongodb+srv://" in mongo_db_url or "tls=true" in mongo_db_url.lower():
            client_kwargs["tlsCAFile"] = ca
        client = pymongo.MongoClient(mongo_db_url, **client_kwargs)
        database = client[DATA_INGESTION_DATABASE_NAME]
        collection = database[DATA_INGESTION_COLLECTION_NAME]
    except Exception as exc:
        logging.warning(f"MongoDB client initialization skipped: {exc}")

app = FastAPI(title="NetworkSecurity Real-World Phishing URL Detector", version="2.0.0")
origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

templates = Jinja2Templates(directory="templates")


class URLPredictRequest(BaseModel):
    url: str
    inspect_live: bool = True


def _load_network_model() -> NetworkModel:
    preprocessor_path = os.path.join("final_model", "preprocessor.pkl")
    model_path = os.path.join("final_model", "model.pkl")
    if not os.path.exists(preprocessor_path) or not os.path.exists(model_path):
        raise HTTPException(
            status_code=503,
            detail="Trained model artifacts not found in final_model/. Run /train first.",
        )
    preprocessor = load_object(preprocessor_path)
    model = load_object(model_path)
    return NetworkModel(preprocessor=preprocessor, model=model)


def _risk_level(prob: float, prediction: int) -> str:
    if prediction == 1:
        if prob >= 0.85:
            return "Critical"
        if prob >= 0.65:
            return "High"
        return "Medium"
    if prob >= 0.35:
        return "Moderate"
    return "Low"


@app.get("/", tags=["ui"])
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/health", tags=["health"])
async def health():
    model_ready = os.path.exists("final_model/model.pkl") and os.path.exists("final_model/preprocessor.pkl")
    return {"status": "ok", "model_ready": model_ready}


@app.get("/train", tags=["training"])
async def train_route():
    try:
        logging.info("Starting training Route")
        train_pipeline = TrainingPipeline()
        artifact = await run_in_threadpool(train_pipeline.run_pipeline)
        return Response(
            f"Training completed successfully! Test F1: {artifact.test_metric_artifact.f1_score:.4f}, "
            f"Precision: {artifact.test_metric_artifact.precision_score:.4f}, "
            f"Recall: {artifact.test_metric_artifact.recall_score:.4f}"
        )
    except Exception as e:
        raise NetworkSecurityException(e, sys)


@app.post("/predict-url", tags=["prediction"])
async def predict_url_route(payload: URLPredictRequest):
    raw_url = payload.url.strip()
    if not raw_url:
        raise HTTPException(status_code=400, detail="URL cannot be empty.")

    try:
        network_model = _load_network_model()
        normalized = normalize_url(raw_url, default_scheme="https")
        features = URLFeatureExtractor.extract_features(normalized)
        feature_df = pd.DataFrame([features], columns=URLFeatureExtractor.FEATURE_COLUMNS)

        y_pred = int(network_model.predict(feature_df)[0])
        probs = network_model.predict_proba(feature_df)[0]
        phishing_prob = float(probs[1])

        live_info = {"checked": False}
        if payload.inspect_live:
            live_info = await run_in_threadpool(URLFeatureExtractor.inspect_live_url, normalized)

        signals = URLFeatureExtractor.explain_features(features)
        return {
            "url": raw_url,
            "normalized_url": normalized,
            "prediction": y_pred,
            "label": "Phishing" if y_pred == 1 else "Legitimate",
            "phishing_probability": round(phishing_prob, 4),
            "risk_level": _risk_level(phishing_prob, y_pred),
            "signals": signals,
            "live_inspection": live_info,
            "features": features,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise NetworkSecurityException(e, sys)


@app.post("/predict", tags=["prediction"])
async def predict_route(request: Request, file: UploadFile = File(...)):
    try:
        logging.info("Starting Prediction route for the New Data")
        df = pd.read_csv(file.file)
        logging.info(f"CSV loaded successfully: {df.shape}")

        batch_pipeline = BatchPredictionPipeline()
        result_df = batch_pipeline.predict_dataframe(df, output_path=PREDICTION_OUTPUT_FILE_PATH)

        display_cols = [c for c in ("URL", "url", "predicted_column", "prediction_label", "phishing_probability") if c in result_df.columns]
        display_df = result_df[display_cols] if display_cols else result_df
        table_html = display_df.to_html(classes="table table-striped", index=False)
        return templates.TemplateResponse(request=request, name="prediction_results.html", context={"table": table_html})
    except HTTPException:
        raise
    except Exception as e:
        raise NetworkSecurityException(e, sys)


if __name__ == "__main__":
    app_run(app, host="0.0.0.0", port=8080)
