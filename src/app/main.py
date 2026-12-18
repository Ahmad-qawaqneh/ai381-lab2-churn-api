
import json
import os
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI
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

model = joblib.load(MODEL_PATH)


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

    return {"churn_probability": round(probability, 3)}
# Lab 5: verify automatic GitOps deployment
