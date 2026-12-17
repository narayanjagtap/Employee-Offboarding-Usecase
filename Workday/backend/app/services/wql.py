"""Restricted WQL subset (SIMULATOR_SPECIFIC grammar; data source allWorkers; field names simulator-defined).

SELECT f1, f2 FROM allWorkers [WHERE cond [AND cond]...] [LIMIT n]
cond := field = 'text' | field = true|false | field IN ('a','b') | field >= 'YYYY-MM-DD' | field <= 'YYYY-MM-DD'
Evaluation is done in Python over the tenant's workers (never string-built SQL).
"""
import re
from datetime import date

from app.core.errors import validation
from app.services import accounts as acc_svc, terminations as term_svc, workers as wsvc

FIELDS = ["workdayID", "employeeID", "worker", "workerType", "active", "hireDate", "terminationDate", "primaryPositionID",
          "supervisoryOrganization", "managerEmployeeID", "hasAdditionalJobs", "pendingTerminationEventID", "workdayAccountState"]
_TOKEN = re.compile(r"\s*(?:(?P<str>'(?:[^']|'')*')|(?P<op>>=|<=|=|,|\(|\))|(?P<word>[A-Za-z_][A-Za-z0-9_]*)|(?P<num>\d+))")


def _err(msg):
    return validation("SIM-WQL-SYNTAX", f"Invalid WQL query: {msg}", "query")


def _tokens(q: str):
    pos, out = 0, []
    q = q.strip()
    while pos < len(q):
        m = _TOKEN.match(q, pos)
        if not m or m.end() == pos:
            raise _err(f"unexpected character at position {pos}")
        kind = m.lastgroup
        val = m.group(kind)
        out.append((kind, val[1:-1].replace("''", "'") if kind == "str" else val))
        pos = m.end()
    return out


def parse(query: str) -> dict:
    t = _tokens(query)
    i = 0

    def peek(k=0):
        return t[i + k] if i + k < len(t) else (None, None)

    def take(kind=None, value=None):
        nonlocal i
        tk = peek()
        if tk[0] is None or (kind and tk[0] != kind) or (value and str(tk[1]).upper() != value):
            raise _err(f"expected {value or kind}, got {tk[1]!r}")
        i += 1
        return tk[1]

    take("word", "SELECT")
    fields = [take("word")]
    while peek()[1] == ",":
        take("op")
        fields.append(take("word"))
    take("word", "FROM")
    src = take("word")
    if src != "allWorkers":
        raise _err(f"unknown data source '{src}' (supported: allWorkers)")
    for f in fields:
        if f not in FIELDS:
            raise _err(f"unknown field '{f}'")
    conds, limit = [], None
    if str(peek()[1]).upper() == "WHERE":
        take()
        while True:
            f = take("word")
            if f not in FIELDS:
                raise _err(f"unknown field '{f}'")
            if str(peek()[1]).upper() == "IN":
                take()
                take("op")
                vals = [take("str")]
                while peek()[1] == ",":
                    take("op")
                    vals.append(take("str"))
                take("op")
                conds.append((f, "IN", vals))
            else:
                op = take("op")
                if op not in ("=", ">=", "<="):
                    raise _err(f"unsupported operator {op}")
                k, v = peek()
                if k == "word" and str(v).lower() in ("true", "false"):
                    take()
                    v = str(v).lower() == "true"
                else:
                    v = take("str")
                conds.append((f, op, v))
            if str(peek()[1]).upper() == "AND":
                take()
                continue
            break
    if str(peek()[1]).upper() == "LIMIT":
        take()
        limit = int(take("num"))
    if peek()[0] is not None:
        raise _err(f"unexpected token {peek()[1]!r}")
    return {"fields": fields, "conds": conds, "limit": limit}


def _row(ctx, w) -> dict:
    now = ctx.now()
    pj = wsvc.primary_job(w, now)
    mgr = wsvc.manager_of(ctx, w)
    terms = term_svc.list_terminations(ctx, w)
    pending = next((t.bp_event.event_id for t in terms if t.bp_event.status == "IN_PROGRESS"), None)
    last_end = next((t for t in terms if t.bp_event.status == "SUCCESSFULLY_COMPLETED"), None)
    acc = acc_svc.account_for(ctx, w)
    return {"workdayID": w.wid, "employeeID": w.worker_number, "worker": w.display_name,
            "workerType": "Employee" if w.worker_type == "EMPLOYEE" else "Contingent Worker", "active": wsvc.is_active(w, now),
            "hireDate": w.hire_date.isoformat(), "terminationDate": last_end.termination_date.isoformat() if last_end else None,
            "primaryPositionID": pj.position.position_id if pj else None,
            "supervisoryOrganization": pj.position.sup_org.name if pj else None, "managerEmployeeID": mgr.worker_number if mgr else None,
            "hasAdditionalJobs": bool(wsvc.additional_jobs(w, now)), "pendingTerminationEventID": pending,
            "workdayAccountState": acc_svc.effective_state(acc, now) if acc else None}


def _match(row: dict, conds) -> bool:
    for f, op, v in conds:
        cur = row.get(f)
        if op == "IN":
            if str(cur) not in v:
                return False
        elif op == "=":
            if isinstance(v, bool):
                if cur is not v:
                    return False
            elif str(cur) != v:
                return False
        else:
            if cur is None:
                return False
            try:
                a, b = date.fromisoformat(str(cur)), date.fromisoformat(v)
            except ValueError:
                raise _err(f"{f} {op} requires YYYY-MM-DD values")
            if (op == ">=" and a < b) or (op == "<=" and a > b):
                return False
    return True


def execute(ctx, query: str, limit: int, offset: int) -> tuple[int, list[dict]]:
    p = parse(query)
    rows = []
    for w in wsvc.list_workers(ctx, include_terminated=True):
        if not wsvc.can_see(ctx, w):
            continue
        r = _row(ctx, w)
        if _match(r, p["conds"]):
            rows.append({f: r[f] for f in p["fields"]})
    if p["limit"] is not None:
        rows = rows[: p["limit"]]
    return len(rows), rows[offset: offset + limit]
