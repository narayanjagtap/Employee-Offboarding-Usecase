# CyberArk PAM simulator (synthetic; no CyberArk product is called)
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN groupadd -r appuser && useradd -r -g appuser appuser
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY app ./app
RUN mkdir -p /data && chown -R appuser:appuser /app /data
USER appuser
ENV DATABASE_URL=sqlite:////data/cyberark_sim.db
VOLUME ["/data"]
EXPOSE 8070
HEALTHCHECK --interval=10s --timeout=5s --retries=6 --start-period=10s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8070/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8070"]
