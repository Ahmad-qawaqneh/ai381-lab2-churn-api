# Lab 3 champion for the Lab 4 local deployment

This branch extends the Lab 2 churn API with MLflow tracking and model promotion.
The training and promotion scripts adapt the official Lab 3 starter.
The existing prediction request and response remain compatible.

## Train and promote with MLflow

Create a virtual environment and install `requirements-training.txt`. Start the
tracking server with `docker compose -f docker-compose.mlflow.yml up -d --wait`.
Open the MLflow UI at http://localhost:5000. From the repository root in PowerShell:

```powershell
$env:GIT_SHA = git rev-parse HEAD
$env:BATCH = "churn-v2-" + (Get-Date -Format yyyyMMddHHmmss)
python -m src.train.train_mlflow
python scripts/promote.py
```

Every candidate uses the same stratified split of `churn_v2.csv`. The input
schema maps `monthly_fee` to `monthly_charges`. MLflow logs the data hash,
source commit, model parameters, F1, AUC, per-contract F1, p95 latency, and
model size. The batch tag keeps different training runs separate.

The gate chooses the highest F1 among candidates within 20 ms p95 for
single-row model inference, keeping part of the request latency budget for
the HTTP service. A replacement needs at least 0.01 absolute F1 improvement.
Replaying the same batch against its recorded champion should exit with code 1.

Promotion registers `churn-model@champion` and exports `artifacts/model.joblib`,
`artifacts/metadata.json`, and `artifacts/champion.json`. The container
packages the promoted model. Its `/health` response reports the image source
commit and MLflow run ID.

## Publish

Open a pull request against `main`. The workflow runs lint and tests, builds
the container, and smoke-tests both endpoints. A push to `main` publishes the
image under that commit's seven-character SHA and updates the existing
`latest` tag. Use the SHA tag in Lab 4 and verify it resolves without
credentials before using it in the Terraform workflow.
