FROM python:3.12-slim AS builder
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY backend/pyproject.toml backend/uv.lock* ./
RUN uv sync --frozen --no-dev || uv sync --no-dev

FROM python:3.12-slim
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN groupadd --system atlasrag && useradd --system --gid atlasrag atlasrag
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY backend .
RUN mkdir -p /data/uploads && chown -R atlasrag:atlasrag /app /data
USER atlasrag
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
