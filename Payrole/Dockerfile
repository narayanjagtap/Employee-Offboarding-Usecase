# Workday Payroll & Finance Clearance Simulator (simulator-specific; never executes payments)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

WORKDIR /app/backend
RUN groupadd -r appuser && useradd -r -g appuser appuser

COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./alembic.ini
RUN mkdir -p /data && chown -R appuser:appuser /app /data

USER appuser
EXPOSE 8060
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=10s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8060/ready')"
# Migrations run on startup (app lifespan -> alembic upgrade head); single worker keeps SQLite writers serialised.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8060", "--workers", "1"]
