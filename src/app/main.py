import json
import os
import time
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

# Find the model relative to this file, not the terminal location.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = PROJECT_ROOT / "artifacts"
CHAMPION_PATH = ARTIFACTS / "model.joblib"
MODEL_PATH = CHAMPION_PATH if CHAMPION_PATH.is_file() else PROJECT_ROOT / "model.joblib"
METADATA_PATH = ARTIFACTS / "metadata.json"

FEATURES = [
    "tenure_months",
    "monthly_charges",
    "contract",
    "internet_service",
    "support_calls",
]


class CustomerInput(BaseModel):
    tenure_months: int = Field(ge=0)
    monthly_charges: float = Field(ge=0)
    contract: str
    internet_service: str
    support_calls: int = Field(ge=0)


app = FastAPI(title="AI381 Lab 2 Churn API")
REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests",
    ["path", "status"],
)

LATENCY = Histogram(
    "http_request_duration_seconds",
    "Request latency",
    ["path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.3, 0.5, 1, 2.5),
)

PREDICTIONS = Histogram(
    "churn_prediction_probability",
    "Predicted churn probability",
    buckets=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
)

REQUESTS.labels("/predict", "500")
model = joblib.load(MODEL_PATH)


@app.middleware("http")
async def observe(request: Request, call_next):
    path = request.url.path

    if path not in ("/predict", "/health"):
        return await call_next(request)

    start = time.perf_counter()
    status = "500"

    try:
        response = await call_next(request)
        status = str(response.status_code)
        return response
    finally:
        LATENCY.labels(path).observe(time.perf_counter() - start)
        REQUESTS.labels(path, status).inc()


@app.get("/health")
def health():
    metadata = json.loads(METADATA_PATH.read_text()) if MODEL_PATH == CHAMPION_PATH else {}
    if commit := os.getenv("GIT_SHA"):
        metadata["model_version"] = commit[:7]
    return {**metadata, "status": "ok"}


@app.post("/predict")
def predict(customer: CustomerInput):
    customer_data = customer.model_dump()
    X = pd.DataFrame([customer_data])[FEATURES]

    probability = float(model.predict_proba(X)[0, 1])
    PREDICTIONS.observe(probability)
    return {"churn_probability": round(probability, 3)}


# Lab 5: verify automatic GitOps deployment
@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
