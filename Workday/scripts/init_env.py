"""Create Workday/.env from .env.example with random secrets (never overwrites an existing .env)."""
import base64, pathlib, secrets, sys
root = pathlib.Path(__file__).resolve().parent.parent
env, example = root / ".env", root / ".env.example"
if env.exists():
    print(".env already exists - not modified"); sys.exit(0)
vals = {
    "POSTGRES_PASSWORD": secrets.token_urlsafe(24),
    "WD_SIM_APP_DB_PASSWORD": secrets.token_urlsafe(24),
    "WD_SIM_DATA_KEY": base64.b64encode(secrets.token_bytes(32)).decode(),
    "WD_SIM_SESSION_PEPPER": secrets.token_urlsafe(32),
}
out = []
for line in example.read_text().splitlines():
    k = line.split("=", 1)[0]
    out.append(f"{k}={vals[k]}" if k in vals else line)
env.write_text("\n".join(out) + "\n")
print("created .env with random secrets (values not printed)")
