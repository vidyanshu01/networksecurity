import io
import os
import pandas as pd
from fastapi.testclient import TestClient

from app import app
from networksecurity.constant.training_pipeline import PREDICTION_OUTPUT_FILE_PATH, SCHEMA_FILE_PATH
from networksecurity.services.url_feature_extractor import URLFeatureExtractor
from networksecurity.utils.main_utils.utils import read_yaml_file


def test_schema_matches_feature_extractor():
    schema = read_yaml_file(SCHEMA_FILE_PATH)
    schema_cols = [list(c.keys())[0] for c in schema["columns"]]
    assert schema_cols[0] == "URL"
    assert schema_cols[-1] == "Result"
    assert schema_cols[1:-1] == URLFeatureExtractor.FEATURE_COLUMNS
    assert len(schema_cols) == len(URLFeatureExtractor.FEATURE_COLUMNS) + 2


def test_url_feature_extractor_signals():
    benign = URLFeatureExtractor.extract_features("https://github.com/fastapi/fastapi")
    assert len(benign) == len(URLFeatureExtractor.FEATURE_COLUMNS)
    assert benign["is_https"] == 1.0
    assert benign["is_official_brand_domain"] == 1.0
    assert benign["has_brand_impersonation"] == 0.0

    phish = URLFeatureExtractor.extract_features("http://paypal-verify-account.xyz/login.php")
    assert phish["is_https"] == 0.0
    assert phish["has_brand_impersonation"] == 1.0
    assert phish["suspicious_tld"] == 1.0
    assert phish["suspicious_keywords_count"] >= 2.0

    ip_phish = URLFeatureExtractor.extract_features("http://192.168.1.50/apple/signin/verify.html")
    assert ip_phish["has_ip_address"] == 1.0
    assert ip_phish["has_brand_impersonation"] == 1.0


def test_fastapi_ui_and_health():
    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    assert "NetworkSecurity URL Threat Detector" in res.text

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["model_ready"] is True


def test_predict_url_endpoint():
    client = TestClient(app)

    legit_cases = [
        "https://www.google.com",
        "https://github.com/fastapi/fastapi",
        "https://www.python.org/downloads/",
        "https://docs.python.org/3/",
        "https://en.wikipedia.org/wiki/Network_security",
        "https://accounts.google.com/v3/signin/identifier",
    ]
    for url in legit_cases:
        res = client.post("/predict-url", json={"url": url, "inspect_live": False})
        assert res.status_code == 200
        body = res.json()
        assert body["prediction"] == 0, f"Expected Legitimate for {url}, got {body}"
        assert body["label"] == "Legitimate"

    phish_cases = [
        "http://paypal-verify-account.xyz/login.php",
        "http://192.168.1.50/apple/signin/verify.html",
        "https://service-mitld.firebaseapp.com/",
        "https://jumptruegallery.000webhostapp.com/download-documents",
    ]
    for url in phish_cases:
        res = client.post("/predict-url", json={"url": url, "inspect_live": False})
        assert res.status_code == 200
        body = res.json()
        assert body["prediction"] == 1, f"Expected Phishing for {url}, got {body}"
        assert body["label"] == "Phishing"


def test_predict_csv_both_formats():
    client = TestClient(app)

    # 1. Pre-extracted sample_data/sample_urls.csv
    sample_path = os.path.join("sample_data", "sample_urls.csv")
    assert os.path.exists(sample_path)
    with open(sample_path, "rb") as f:
        res = client.post("/predict", files={"file": ("sample_urls.csv", f, "text/csv")})
    assert res.status_code == 200
    assert "Predicted Data" in res.text
    assert "Phishing" in res.text and "Legitimate" in res.text

    # 2. Raw URL-only CSV
    raw_csv = pd.DataFrame({
        "url": [
            "https://www.python.org/downloads/",
            "http://paypal-verify-account.xyz/login.php",
        ]
    }).to_csv(index=False).encode("utf-8")
    res2 = client.post("/predict", files={"file": ("urls.csv", io.BytesIO(raw_csv), "text/csv")})
    assert res2.status_code == 200
    out_df = pd.read_csv(PREDICTION_OUTPUT_FILE_PATH)
    assert list(out_df["predicted_column"]) == [0, 1]
