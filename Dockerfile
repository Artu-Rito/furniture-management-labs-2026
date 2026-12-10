FROM python:3.11.9-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 RUFF_CACHE_DIR=/tmp/ruff-cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY tests ./tests
COPY migrations ./migrations
COPY scripts ./scripts
COPY alembic.ini pytest.ini pyproject.toml ./
RUN useradd --uid 10001 --create-home student
USER student
CMD ["sh", "-c", "alembic upgrade head && python -m src.seed && exec uvicorn src.main:app --host 0.0.0.0 --port 8000"]
