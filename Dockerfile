FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY backend/requirements-render.txt backend/requirements-render.txt
RUN pip install --no-cache-dir -r backend/requirements-render.txt

COPY backend/ backend/
COPY scripts/ scripts/

EXPOSE 8000

CMD alembic -c backend/alembic.ini upgrade head && uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000}
