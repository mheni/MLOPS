# 1) Base image: Python 3.12 on a minimal Debian ("slim")
FROM python:3.12-slim

# 2) Python/pip behaviour inside the container
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# 3) Working directory inside the image
WORKDIR /app

# 4) Install dependencies FIRST (this layer is cached as long as requirements.txt is unchanged)
COPY requirements.txt .
RUN pip install -r requirements.txt

# 5) Copy the application code and the trained model
COPY app ./app
COPY model ./model

# 6) Do not run as root: create an unprivileged user
RUN useradd --create-home --uid 10001 appuser
USER 10001

# 7) Documentation of the listening port (does not publish it by itself)
EXPOSE 8000

# 8) Let Docker check that the API answers
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# 9) Command executed when the container starts
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
