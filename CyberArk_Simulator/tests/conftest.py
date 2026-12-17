"""Fixtures: a fresh temporary SQLite database per test, seeded through the app lifespan."""
import os
import tempfile

_BOOT = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_BOOT}/boot.db".replace("\\", "/")
os.environ["SIM_SHARED_DEMO_TOKEN"] = "test-shared-demo-token-0123456789abcdef"
os.environ["CPM_CYCLE_SECONDS"] = "3"
os.environ["UI_DEMO_PASSWORD"] = "DemoPass!2026"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import db as dbmod  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402

S = get_settings()
SHARED = os.environ["SIM_SHARED_DEMO_TOKEN"]
ADMIN = {"X-Admin-Key": S.admin_api_key}
UI = {"X-Requested-With": "cyberarksim-ui"}
PV = "/PasswordVault/API"
PIM = "/PasswordVault/WebServices/PIMServices.svc"


@pytest.fixture()
def raw_client(tmp_path):
    dbmod.use_database(f"sqlite:///{tmp_path.as_posix()}/test.db")
    with TestClient(app) as client:
        yield client


@pytest.fixture()
def c(raw_client):
    """Client authenticated with the shared demo token (vault user svc-supportflo), raw Authorization header."""
    raw_client.headers["Authorization"] = SHARED
    return raw_client


@pytest.fixture()
def admin_tok(raw_client):
    tok = raw_client.post(f"{PV}/auth/CyberArk/Logon",
                          json={"username": "pam.admin", "password": S.ui_demo_password}).json()
    return tok


@pytest.fixture()
def ui(raw_client):
    raw_client.post("/_ui/login", json={"username": "pam.admin", "password": S.ui_demo_password},
                    headers=UI).raise_for_status()
    return raw_client
