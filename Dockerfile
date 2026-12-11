
# Stage 1: Install Python dependencies
FROM python:3.12.15-slim-trixie AS builder

WORKDIR /build

COPY requirements-runtime.txt .

RUN python -m pip install --no-cache-dir \
    --prefix=/install \
    -r requirements-runtime.txt


# Stage 2: Run the application
FROM python:3.12.15-slim-trixie AS runtime

WORKDIR /app

# Copy installed dependencies from builder
COPY --from=builder /install /usr/local

# Copy the new API and trained model
COPY src/ ./src/
COPY artifacts/model.joblib artifacts/metadata.json ./artifacts/
ARG GIT_SHA=local
ENV GIT_SHA=${GIT_SHA}

# Create and use a non-root account
RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# Check whether the API is healthy
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
