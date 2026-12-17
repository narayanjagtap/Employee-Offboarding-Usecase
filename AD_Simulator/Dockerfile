# Active Directory simulator (synthetic). Data lives in /data (named volume); the bundled ad_directory.json seeds it on first start.
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN groupadd -r appuser && useradd -r -g appuser appuser
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY *.py *.json ./
RUN mkdir -p /app/seed /data && cp ad_directory.json /app/seed/ && chown -R appuser:appuser /app /data
USER appuser
ENV AD_SIM_DB_FILE=/data/ad_directory.json
EXPOSE 5000
HEALTHCHECK --interval=10s --timeout=5s --retries=6 --start-period=10s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health')"
CMD ["sh", "-c", "[ -f /data/ad_directory.json ] || cp /app/seed/ad_directory.json /data/ad_directory.json; exec python ad_rest_server.py"]
