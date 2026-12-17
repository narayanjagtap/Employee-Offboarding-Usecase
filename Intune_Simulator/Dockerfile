# Intune simulator (synthetic). Data lives in /data (named volume); the bundled intune_directory.json seeds it on first start.
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN groupadd -r appuser && useradd -r -g appuser appuser
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY *.py *.json ./
RUN mkdir -p /app/seed /data && cp intune_directory.json /app/seed/ && chown -R appuser:appuser /app /data
USER appuser
ENV INTUNE_DB_FILE=/data/intune_directory.json
EXPOSE 5001
HEALTHCHECK --interval=10s --timeout=5s --retries=6 --start-period=10s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5001/api/intune/health')"
CMD ["sh", "-c", "[ -f /data/intune_directory.json ] || cp /app/seed/intune_directory.json /data/intune_directory.json; exec python intune_rest_server.py"]
