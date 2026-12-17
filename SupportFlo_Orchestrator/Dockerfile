# SupportFlo Orchestrator + Control Centre (one service, one UI) + SMTP mail catcher
FROM node:22-alpine AS ui
WORKDIR /ui
COPY control_centre/package.json control_centre/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY control_centre/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN groupadd -r appuser && useradd -r -g appuser appuser
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY app ./app
COPY --from=ui /ui/dist ./control_centre/dist
RUN mkdir -p /data && chown -R appuser:appuser /app /data
USER appuser
ENV ORCH_DB_PATH=/data/orchestrator.db P_SMTP_HOST=0.0.0.0
EXPOSE 8000 2525
HEALTHCHECK --interval=10s --timeout=5s --retries=6 --start-period=15s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
