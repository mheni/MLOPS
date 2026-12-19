# Multi-stage build: the model is trained DURING the build, with the exact
# library versions of the image (no model.pkl to copy from your PC).
#
#   docker build -t iris-model:1.0 .
#   docker build --build-arg MODEL_KIND=logreg --build-arg MODEL_VERSION=2.0 -t iris-model:2.0 .

# ---- Stage 1: common base (Python + dependencies) ----
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# ---- Stage 2: training ----
FROM base AS train

ARG MODEL_KIND=rf
ARG MODEL_VERSION=1.0

COPY train.py .
RUN python train.py --model "${MODEL_KIND}" --version "${MODEL_VERSION}"

# ---- Stage 3: runtime image (API + trained model only) ----
FROM base AS runtime

COPY app ./app
COPY --from=train /app/model ./model

RUN useradd --create-home --uid 10001 appuser
USER 10001

EXPOSE 8000

# Used by Docker / Compose only. Kubernetes ignores HEALTHCHECK and uses probes.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
