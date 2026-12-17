# Workday Simulator backend (API, background worker and one-shot migrate/bootstrap share this image).
# Build context: the Workday/ project root (compose.yaml sets it).
FROM python:3.11-alpine3.20

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    WD_SIM_WSDL_DIR=/app/wsdl

# postgresql16-client provides a pg_dump that matches the PostgreSQL 16 server (used by backups)
RUN apk add --no-cache postgresql16-client tzdata \
 && addgroup -S wdsim && adduser -S -G wdsim -h /app wdsim

WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

# Only the archived v47.1 WSDLs the simulator implements (schema validation and the WSDL subset are built from them)
COPY ["docs/Official documentation links/specifications/soap/v47.1/Staffing.wsdl", \
      "docs/Official documentation links/specifications/soap/v47.1/Human_Resources.wsdl", \
      "docs/Official documentation links/specifications/soap/v47.1/Integrations.wsdl", "/app/wsdl/"]
COPY backend/alembic.ini ./alembic.ini
COPY backend/alembic ./alembic
COPY backend/app ./app

RUN mkdir -p /backups /var/lib/wdsim-secrets \
 && chown -R wdsim:wdsim /backups /var/lib/wdsim-secrets \
 && chmod 700 /var/lib/wdsim-secrets
USER wdsim
EXPOSE 8040
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8040", "--proxy-headers"]
