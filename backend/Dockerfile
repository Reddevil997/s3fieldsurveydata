FROM python:3.13-slim
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONPATH=/app
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && python -m app.cli init-jobs && (python -m app.cli bootstrap || true) && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers"]
