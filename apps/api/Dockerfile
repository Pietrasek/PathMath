FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

RUN pip install --no-cache-dir uv==0.13.9

COPY pyproject.toml ./
COPY packages/shared-schemas/pyproject.toml packages/shared-schemas/pyproject.toml
COPY packages/shared-schemas/python packages/shared-schemas/python
COPY packages/math-engine/pyproject.toml packages/math-engine/pyproject.toml
COPY packages/math-engine/math_engine packages/math-engine/math_engine
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY apps/api/app apps/api/app

RUN uv sync --no-dev --package api

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser
USER 10001

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
