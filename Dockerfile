# syntax=docker/dockerfile:1
FROM python:3.13.7-slim-bookworm@sha256:adafcc17694d715c905b4c7bebd96907a1fd5cf183395f0ebc4d3428bd22d92d AS dependencies
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MLFLOW_DISABLE_AGENT_HINT=1 PATH="/opt/venv/bin:$PATH"
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv
WORKDIR /app
COPY requirements-linux.lock ./
RUN pip install --no-cache-dir -r requirements-linux.lock \
    && pip install --no-cache-dir setuptools==82.0.1 wheel==0.46.3

FROM dependencies AS runtime
COPY pyproject.toml README.md ./
COPY src/ ./src/
RUN pip install --no-deps --no-build-isolation -e . \
    && pip check \
    && groupadd --gid 10001 triptime \
    && useradd --uid 10001 --gid 10001 --no-create-home triptime
ENV TRIPTIME_EXPERIMENT_DIR=/models/experiment HOME=/tmp
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=40s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3).read()"]
CMD ["python", "-m", "uvicorn", "triptime.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]

FROM runtime AS checks
USER root
COPY requirements-ci.lock requirements-ml.lock ./
RUN pip install --no-cache-dir -r requirements-ci.lock && pip check
COPY tests/ ./tests/
COPY scripts/ ./scripts/
COPY docs/model-plan.md ./docs/model-plan.md
CMD ["python", "scripts/ci_check.py"]

# Make an unqualified `docker build .` produce the non-root serving image.
FROM runtime AS production
