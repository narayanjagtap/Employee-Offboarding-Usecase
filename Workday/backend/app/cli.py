"""Operator CLI: python -m app.cli <command>. Prints no secret unless the command exists to create one (and then only once)."""
import argparse
import json
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import session_scope
from app.core.migrations import upgrade


def cmd_migrate(_a) -> int:
    upgrade(get_settings().effective_migration_url)
    print("migrations: at head")
    return 0


def cmd_bootstrap(a) -> int:
    """Migrate, create the bootstrap admin if none, and seed the default fixture when the database has no tenant."""
    from app.models import Tenant
    from app.security import console_auth
    from app.services import scenario
    upgrade(get_settings().effective_migration_url)
    with session_scope() as db:
        pw = console_auth.ensure_bootstrap_admin(db)
        if pw:
            path = scenario.save_local_credentials({"tenant_alias": "_console", "new_credentials": [],
                                                    "new_console_users": [{"username": "admin", "password": pw, "roles": ["bootstrap"]}]})
            print(f"bootstrap admin created; one-time password written to {path} (private file; not printed)" if path else
                  "bootstrap admin created; set WD_SIM_BOOTSTRAP_ADMIN_PASSWORD to control the password")
        if a.seed and not db.execute(select(Tenant.id).limit(1)).first():
            res = scenario.seed(db, a.fixture, "bootstrap", actor="cli")
            db.commit()
            path = scenario.save_local_credentials(res)
            print(f"seeded {a.fixture}: {json.dumps(res['created'])}; credentials written to {path} (private file; not printed)")
    return 0


def cmd_seed(a) -> int:
    from app.services import scenario
    with session_scope() as db:
        res = scenario.seed(db, a.fixture, a.run_key, actor="cli", tenant_alias=a.tenant)
        db.commit()
    path = scenario.save_local_credentials(res)
    print(f"seeded {a.fixture} run_key={a.run_key}: {json.dumps(res['created'])}")
    if res["new_credentials"] or res["new_console_users"]:
        print(f"new credentials written to {path} (private file; not printed)")
    return 0


def cmd_create_qa_key(a) -> int:
    from app.models import Tenant
    from app.security import qa_keys
    with session_scope() as db:
        t = db.execute(select(Tenant).where(Tenant.tenant_alias == a.tenant)).scalar_one_or_none()
        if t is None:
            print(f"tenant {a.tenant} not found", file=sys.stderr)
            return 2
        key = qa_keys.create(db, [t.id], a.scopes.split(","), a.days)
    print(key)  # the one place the key is shown; it is stored only as an Argon2 hash
    return 0


def cmd_backup(a) -> int:
    from app.services import backup
    print(json.dumps(backup.run_backup(a.label)))
    return 0


def cmd_verify_audit(a) -> int:
    from app.models import Tenant
    from app.services import audit
    ok = True
    with session_scope() as db:
        for t in db.execute(select(Tenant)).scalars():
            r = audit.verify_chain(db, t.id)
            ok &= bool(r.get("valid"))
            print(t.tenant_alias, json.dumps(r))
    return 0 if ok else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate").set_defaults(fn=cmd_migrate)
    b = sub.add_parser("bootstrap")
    b.add_argument("--seed", action="store_true")
    b.add_argument("--fixture", default="planned-manager-v1")
    b.set_defaults(fn=cmd_bootstrap)
    s = sub.add_parser("seed")
    s.add_argument("fixture")
    s.add_argument("--run-key", required=True)
    s.add_argument("--tenant", default=None)
    s.set_defaults(fn=cmd_seed)
    q = sub.add_parser("create-qa-key")
    q.add_argument("--tenant", default="demo-enterprise")
    q.add_argument("--scopes", default="oracle.read,seed,clock")
    q.add_argument("--days", type=int, default=30)
    q.set_defaults(fn=cmd_create_qa_key)
    k = sub.add_parser("backup")
    k.add_argument("--label", default="cli")
    k.set_defaults(fn=cmd_backup)
    sub.add_parser("verify-audit").set_defaults(fn=cmd_verify_audit)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
