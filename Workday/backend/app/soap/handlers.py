"""SOAP operation handlers. Each returns a wd: response element, or None for an empty output message (Update_Workday_Account)."""
import math
from datetime import date, datetime, time, timezone

from sqlalchemy import select

from app.core.errors import DomainError, validation
from app.core.ids import det_wid
from app.models import BpEvent, ImportItem, ImportProcess, Termination, TerminationVersion, WorkdayAccount, Worker
from app.security.principal import require_bp
from app.services import accounts, bp_engine as bp, imports as imp_svc, profile as profile_svc, terminations as ts, workers as wsvc
from app.services.context import Ctx
from app.soap.xml import (SoapFault, as_date, as_datetime, boolean, child, children, dt, ids_of, path_of, q, ref, response_root, sub,
                          text)

STATUS_DESC = bp.STATUS_DESCRIPTOR
IMPORT_STATUS = {"QUEUED": "Queued", "PROCESSING": "Processing", "COMPLETED": "Completed", "COMPLETED_WITH_ERRORS": "Completed_with_Errors",
                 "FAILED": "Failed", "PAUSED": "Paused"}


class ValidateOnlyRollback(Exception):
    """Raised by a handler in X-Validate-Only mode after validation succeeded, so the router rolls back and returns `response`."""

    def __init__(self, response=None):
        self.response = response


def _zone(ctx: Ctx) -> str:
    return profile_svc.active(ctx.db, ctx.tenant_id)[1].soap_datetime_zone


def _invalid_ref(el, what: str) -> SoapFault:
    vals = ", ".join(f"{t}={v}" for t, v in ids_of(el)) or "(none)"
    msg = f"Invalid ID value. '{vals}' is not a valid ID value for type = {what}"
    return SoapFault("SOAP-ENV:Client.validationError", f"Validation error occurred. {msg}",
                     [{"Message": msg, "Xpath": path_of(el) if el is not None else "", "Code": "SIM-VAL-INVALID-ID"}])


def resolve_worker(ctx: Ctx, ref_el, allowed: tuple[str, ...], what: str) -> Worker:
    for t, v in ids_of(ref_el):
        if t in allowed and v:
            w = wsvc.find_worker(ctx, t, v)
            if w is not None and wsvc.can_see(ctx, w):
                return w
    raise _invalid_ref(ref_el, what)


def resolve_event(ctx: Ctx, ref_el, what: str = "Action_Event", lock: bool = False) -> BpEvent:
    for t, v in ids_of(ref_el):
        try:
            if t == "WID":
                ev = bp.get_event(ctx, wid=v, lock=lock)
            elif t == "Event_ID":
                ev = bp.get_event(ctx, event_id=v, lock=lock)
            else:
                continue
        except DomainError:
            continue
        if wsvc.can_see(ctx, ev.subject) and ctx.principal.has_bp(ev.definition.bp_type, "VIEW"):
            return ev
    raise _invalid_ref(ref_el, what)


def _reason_ref(el) -> tuple[str, str]:
    for t, v in ids_of(el):
        if t == "WID":
            return "WID", v
        if t in ("Termination_Subcategory_ID", "Event_Classification_Subcategory_ID"):
            return "Termination_Subcategory_ID", v
    raise SoapFault("SOAP-ENV:Client.validationError", "Validation error occurred. Invalid reason reference.",
                    [{"Message": "Primary_Reason_Reference must use WID, Termination_Subcategory_ID or Event_Classification_Subcategory_ID.",
                      "Xpath": path_of(el) if el is not None else "", "Code": "SIM-VAL-INVALID-REASON"}])


def _yes_no(el) -> bool | None:
    for t, v in ids_of(el):
        if t == "Yes_No_Type_ID":
            return v.lower() in ("yes", "y", "true", "1")
    return None


def event_ref(parent, name: str, ev: BpEvent):
    s = ev.subject
    desc = f"{bp.BP_TYPE_NAMES.get(ev.definition.bp_type, ev.definition.bp_type)}: {s.display_name} ({s.worker_number})"
    return ref(parent, name, [("WID", ev.wid)], desc)


def _bp_params(req) -> tuple[bool, str | None]:
    p = child(req, "Business_Process_Parameters")
    return bool(boolean(p, "Auto_Complete", default=False)), text(p, "Comment_Data", "Comment")


# ------------------------------------------------------------------ Staffing
def _termination_input(ctx: Ctx, data, kind: str, auto: bool, comment: str | None) -> tuple[Worker, ts.TerminationInput]:
    if kind == "TERMINATION":
        worker = resolve_worker(ctx, child(data, "Employee_Reference"), ("WID", "Employee_ID"), "Employee")
        tdate = as_date(data, "Termination_Date", xpath="Termination_Date")
        ev_data = child(data, "Terminate_Event_Data")
        subs = children(data, "End_Additional_Job_Sub_Process")
        if subs:
            raise SoapFault("SOAP-ENV:Client.validationError", "Validation error occurred. End_Additional_Job_Sub_Process is not supported.",
                            [{"Message": "End_Additional_Job_Sub_Process is not supported by this simulator release.",
                              "Code": "SIM-SOAP-SUBPROCESS-UNSUPPORTED", "Xpath": path_of(subs[0])}])
    else:
        worker = resolve_worker(ctx, child(data, "Contingent_Worker_Reference"), ("WID", "Contingent_Worker_ID"), "Contingent_Worker")
        tdate = as_date(data, "Contract_End_Date", xpath="Contract_End_Date")
        ev_data = child(data, "End_Contract_Event_Data")
    rt, rv = _reason_ref(child(ev_data, "Primary_Reason_Reference"))
    secondary = tuple(v for el in children(ev_data, "Secondary_Reason_Reference") for t, v in ids_of(el)
                      if t in ("Termination_Subcategory_ID", "Event_Classification_Subcategory_ID"))
    return worker, ts.TerminationInput(
        kind=kind, termination_date=tdate, primary_reason_ref=rv, reason_ref_type=rt, last_day_of_work=as_date(ev_data, "Last_Day_of_Work"),
        secondary_reason_refs=secondary, regrettable=_yes_no(child(ev_data, "Regrettable_Reference")),
        eligible_for_rehire=_yes_no(child(ev_data, "Eligible_for_Hire_Reference")),
        close_position=bool(boolean(ev_data, "Close_Position", default=False)),
        notification_date=as_date(ev_data, "Notification_Date"), resignation_date=as_date(ev_data, "Resignation_Date"),
        pay_through_date=as_date(ev_data, "Pay_Through_Date"), auto_complete=auto, comment=comment, acknowledge_warnings=True)


def _initiate(ctx: Ctx, worker: Worker, inp: ts.TerminationInput, resp_name: str, validate_only: bool):
    resp = response_root(resp_name)
    term = ts.initiate(ctx, worker, inp, "ISU")
    if validate_only:
        raise ValidateOnlyRollback(resp)  # validated through the real service; nothing is persisted and no reference is returned
    event_ref(resp, "Event_Reference", term.bp_event)
    return resp


def terminate_employee(ctx: Ctx, req, validate_only: bool):
    auto, comment = _bp_params(req)
    worker, inp = _termination_input(ctx, child(req, "Terminate_Employee_Data"), "TERMINATION", auto, comment)
    require_bp(ctx.principal, "TERMINATION", "INITIATE")
    return _initiate(ctx, worker, inp, "Terminate_Employee_Event_Response", validate_only)


def end_contingent_worker_contract(ctx: Ctx, req, validate_only: bool):
    auto, comment = _bp_params(req)
    worker, inp = _termination_input(ctx, child(req, "End_Contingent_Worker_Contract_Data"), "CONTRACT_END", auto, comment)
    require_bp(ctx.principal, "END_CONTINGENT_WORKER_CONTRACT", "INITIATE")
    return _initiate(ctx, worker, inp, "End_Contingent_Worker_Contract_Response", validate_only)


def import_terminate_employee(ctx: Ctx, req, validate_only: bool):
    require_bp(ctx.principal, "TERMINATION", "INITIATE")
    hvs = children(req, "Terminate_Employee_Information_HV")
    if not hvs:
        raise SoapFault("SOAP-ENV:Client.validationError", "Validation error occurred. At least one Terminate_Employee_Information_HV is required.",
                        [{"Message": "The import contains no termination requests.", "Code": "SIM-IMPORT-EMPTY",
                          "Xpath": "/wd:Import_Terminate_Employee_Request[1]"}])
    if len(hvs) > imp_svc.MAX_ITEMS:
        raise SoapFault("SOAP-ENV:Client.validationError", "Validation error occurred. Too many items.",
                        [{"Message": f"At most {imp_svc.MAX_ITEMS} items per import.", "Code": "SIM-IMPORT-TOO-LARGE"}])
    items = []
    for n, hv in enumerate(hvs, start=1):
        auto, comment = _bp_params(hv)
        data = child(hv, "Terminate_Employee_Data")
        emp_ids = ids_of(child(data, "Employee_Reference"))
        wref = (next(((t, v) for t, v in emp_ids if t == "Employee_ID"), None)
                or next(((t, v) for t, v in emp_ids if t == "WID"), ("Employee_ID", "")))
        ev_data = child(data, "Terminate_Event_Data")
        rt, rv = _reason_ref(child(ev_data, "Primary_Reason_Reference"))
        ldw = as_date(ev_data, "Last_Day_of_Work")
        items.append({"worker_ref_type": wref[0], "worker_ref": wref[1], "termination_date": as_date(data, "Termination_Date").isoformat(),
                      "last_day_of_work": ldw.isoformat() if ldw else None, "reason_ref_type": rt, "reason_ref": rv,
                      "auto_complete": auto, "comment": comment, "line": n})
    if validate_only:
        errors = []
        for it in items:
            sp = ctx.db.begin_nested()
            try:
                w = wsvc.find_worker(ctx, it["worker_ref_type"], it["worker_ref"])
                if w is None or not wsvc.can_see(ctx, w):
                    raise validation("SIM-VAL-WORKER-NOT-FOUND", f"Worker {it['worker_ref']} not found.")
                ts.initiate(ctx, w, ts.TerminationInput(kind="TERMINATION", termination_date=date.fromisoformat(it["termination_date"]),
                                                        primary_reason_ref=it["reason_ref"], reason_ref_type=it["reason_ref_type"]), "ISU")
            except DomainError as e:
                errors.append({"Message": e.message, "Code": e.code,
                               "Xpath": f"/wd:Import_Terminate_Employee_Request[1]/wd:Terminate_Employee_Information_HV[{it['line']}]"})
            finally:
                sp.rollback()
        if errors:
            raise SoapFault("SOAP-ENV:Client.validationError", "Validation error occurred.", errors[:100])
        raise ValidateOnlyRollback(response_root("Put_Import_Process_Response"))
    imp = imp_svc.submit(ctx, items, source="SOAP")
    resp = response_root("Put_Import_Process_Response")
    ref(resp, "Import_Process_Reference", [("WID", imp.wid), ("Background_Process_Instance_ID", imp.background_process_id)],
        f"Import Terminate Employee {imp.background_process_id}")
    ref(resp, "Header_Instance_Reference", [("WID", imp.header_wid)])
    return resp


# ------------------------------------------------------------------ Human_Resources
def _paging(req, default=100, maximum=999) -> tuple[int, int]:
    f = child(req, "Response_Filter")
    try:
        page = int(text(f, "Page") or 1)
        count = int(text(f, "Count") or default)
    except ValueError:
        page, count = 0, 0
    if page < 1 or count < 1 or count > maximum:
        raise SoapFault("SOAP-ENV:Client.validationError", "Validation error occurred. Invalid paging.",
                        [{"Message": f"Page must be >= 1 and Count between 1 and {maximum}.", "Code": "SIM-VAL-PAGING",
                          "Xpath": path_of(f) if f is not None else ""}])
    return page, count


def _results(resp, total: int, page: int, count: int, page_results: int):
    r = sub(resp, "Response_Results")
    sub(r, "Total_Results", total)
    sub(r, "Total_Pages", max(1, math.ceil(total / count)) if total else 0)
    sub(r, "Page_Results", page_results)
    sub(r, "Page", page)


def _as_of(ctx: Ctx, req) -> None:
    d = as_date(child(req, "Response_Filter"), "As_Of_Effective_Date")
    if d is not None:
        ctx._now = datetime.combine(d, time(23, 59, 59), tzinfo=timezone.utc)


def _latest_completed_termination(ctx: Ctx, w: Worker) -> Termination | None:
    for t in ts.list_terminations(ctx, w):
        if t.bp_event.status == "SUCCESSFULLY_COMPLETED" and t.kind != "ADDITIONAL_JOB_END":
            return t
    return None


def get_workers(ctx: Ctx, req, validate_only: bool):
    _as_of(ctx, req)
    now = ctx.now()
    zone = _zone(ctx)
    page, count = _paging(req)
    refs_el = child(req, "Request_References")
    crit = child(req, "Request_Criteria")
    grp = child(req, "Response_Group")
    g = {k: boolean(grp, k, default=d) for k, d in (("Include_Reference", True), ("Include_Personal_Information", True),
                                                      ("Include_Employment_Information", True), ("Include_Organizations", True),
                                                      ("Include_Additional_Jobs", False), ("Include_User_Account", False),
                                                      ("Include_Transaction_Log_Data", False))}
    if refs_el is not None:
        skip = refs_el.get(q("Skip_Non_Existing_Instances")) in ("1", "true")
        workers = []
        for wr in children(refs_el, "Worker_Reference"):
            try:
                workers.append(resolve_worker(ctx, wr, ("WID", "Employee_ID", "Contingent_Worker_ID"), "Worker"))
            except SoapFault:
                if not skip:
                    raise
    else:
        workers = [w for w in wsvc.list_workers(ctx, include_terminated=True) if wsvc.can_see(ctx, w)]
        if boolean(crit, "Exclude_Inactive_Workers", default=False):
            workers = [w for w in workers if wsvc.is_active(w, now)]
        if boolean(crit, "Exclude_Employees", default=False):
            workers = [w for w in workers if w.worker_type != "EMPLOYEE"]
        if boolean(crit, "Exclude_Contingent_Workers", default=False):
            workers = [w for w in workers if w.worker_type != "CONTINGENT_WORKER"]
        org_ids = {v for el in children(crit, "Organization_Reference") for t, v in ids_of(el) if t in ("Organization_Reference_ID", "WID")}
        if org_ids:
            workers = [w for w in workers if any(j.position.sup_org.org_ref_id in org_ids or j.position.sup_org.wid in org_ids for j in w.jobs)]
        tl = child(crit, "Transaction_Log_Criteria_Data", "Transaction_Date_Range_Data")
        if tl is not None:
            uf, ut = as_datetime(tl, "Updated_From", zone=zone), as_datetime(tl, "Updated_Through", zone=zone)
            ef, et = as_datetime(tl, "Effective_From", zone=zone), as_datetime(tl, "Effective_Through", zone=zone)
            keep = []
            for w in workers:
                for t in ts.list_terminations(ctx, w):
                    vs = list(ctx.db.execute(select(TerminationVersion).where(TerminationVersion.termination_id == t.id)).scalars())
                    eff = ts.native_effective_of(t)
                    if any((uf is None or v.logical_at >= uf) and (ut is None or v.logical_at <= ut) for v in vs) and \
                            (ef is None or eff >= ef) and (et is None or eff <= et):
                        keep.append(w)
                        break
            workers = keep
    total = len(workers)
    sel = workers[(page - 1) * count: page * count]
    resp = response_root("Get_Workers_Response")
    _results(resp, total, page, count, len(sel))
    data = sub(resp, "Response_Data")
    for w in sel:
        _worker_el(ctx, data, w, g, now, zone)
    return resp


def _worker_ids(w: Worker) -> list[tuple[str, str]]:
    return [("WID", w.wid), ("Employee_ID" if w.worker_type == "EMPLOYEE" else "Contingent_Worker_ID", w.worker_number)]


def _position_el(ctx: Ctx, parent, job, primary: bool):
    jd = sub(parent, "Worker_Job_Data", Primary_Job="1" if primary else "0")
    pos = job.position
    pd = sub(jd, "Position_Data", Effective_Date=job.start_date.isoformat())
    ref(pd, "Position_Reference", [("WID", pos.wid), ("Position_ID", pos.position_id)], pos.business_title)
    sub(pd, "Position_ID", pos.position_id)
    sub(pd, "Position_Title", pos.business_title)
    sub(pd, "Business_Title", pos.business_title)
    sub(pd, "Start_Date", job.start_date)
    if job.end_date:
        sub(pd, "End_Employment_Date", job.end_date)
    jp = sub(pd, "Job_Profile_Summary_Data")
    ref(jp, "Job_Profile_Reference", [("WID", det_wid(ctx.tenant.tenant_alias, "jobprofile", pos.job_profile_id)),
                                      ("Job_Profile_ID", pos.job_profile_id)], pos.job_profile_name)
    sub(jp, "Job_Profile_Name", pos.job_profile_name)
    bs = sub(pd, "Business_Site_Summary_Data")
    ref(bs, "Location_Reference", [("WID", pos.location.wid), ("Location_ID", pos.location.location_id)], pos.location.name)
    sub(bs, "Name", pos.location.name)
    if job.end_date:
        sub(pd, "End_Date", job.end_date)


def _worker_el(ctx: Ctx, data, w: Worker, g: dict, now, zone: str):
    we = sub(data, "Worker")
    if g["Include_Reference"]:
        ref(we, "Worker_Reference", _worker_ids(w), w.display_name)
    sub(we, "Worker_Descriptor", w.display_name)
    wd_ = sub(we, "Worker_Data")
    sub(wd_, "Worker_ID", w.worker_number)
    acc = accounts.account_for(ctx, w)
    if acc:
        sub(wd_, "User_ID", acc.user_name)
    if g["Include_Personal_Information"]:
        pd = sub(wd_, "Personal_Data")
        nd = sub(sub(sub(pd, "Name_Data"), "Legal_Name_Data"), "Name_Detail_Data", Formatted_Name=w.display_name,
                 Reporting_Name=f"{w.legal_last_name}, {w.legal_first_name}")
        ref(nd, "Country_Reference", [("ISO_3166-1_Alpha-2_Code", wsvc.worker_country(w, now))])
        sub(nd, "First_Name", w.legal_first_name)
        sub(nd, "Last_Name", w.legal_last_name)
    active = wsvc.is_active(w, now)
    term = _latest_completed_termination(ctx, w)
    terminated = not active and term is not None
    if g["Include_Employment_Information"]:
        ed = sub(wd_, "Employment_Data")
        pj = wsvc.primary_job(w, now)
        if pj is None:
            prim = sorted([j for j in w.jobs if j.is_primary], key=lambda j: j.id)
            pj = prim[-1] if prim else None
        if pj is not None:
            _position_el(ctx, ed, pj, True)
        if g["Include_Additional_Jobs"]:
            for j in wsvc.additional_jobs(w, now):
                _position_el(ctx, ed, j, False)
        sd = sub(ed, "Worker_Status_Data")
        sub(sd, "Active", active)
        sub(sd, "Hire_Date", w.hire_date)
        sub(sd, "Original_Hire_Date", w.original_hire_date)
        if terminated:
            sub(sd, "End_Employment_Date", term.termination_date)
        sub(sd, "Terminated", terminated)
        if terminated:
            sub(sd, "Termination_Date", term.termination_date)
            if term.pay_through_date:
                sub(sd, "Pay_Through_Date", term.pay_through_date)
            ref(sd, "Primary_Termination_Reason_Reference", [("WID", term.reason.wid), ("Termination_Subcategory_ID", term.reason.reason_ref_id)],
                term.reason.name)
            cat = "Terminate_Employee_Voluntary" if term.reason.category == "VOLUNTARY" else "Terminate_Employee_Involuntary"
            ref(sd, "Primary_Termination_Category_Reference", [("Termination_Category_ID", cat)], term.reason.category.title())
            sub(sd, "Termination_Involuntary", term.involuntary)
            if term.eligible_for_rehire is not None:
                ref(sd, "Eligible_for_Hire_Reference", [("Yes_No_Type_ID", "Yes" if term.eligible_for_rehire else "No")])
            if term.regrettable is not None:
                sub(sd, "Regrettable_Termination", term.regrettable)
            if term.last_day_of_work:
                sub(sd, "Termination_Last_Day_of_Work", term.last_day_of_work)
            if term.resignation_date:
                sub(sd, "Resignation_Date", term.resignation_date)
        sub(sd, "Rehire", sum(1 for j in w.jobs if j.is_primary) > 1)
    if g["Include_Organizations"]:
        pj = wsvc.primary_job(w, now)
        if pj is not None:
            od = sub(wd_, "Organization_Data")
            org = pj.position.sup_org
            wo = sub(od, "Worker_Organization_Data")
            ref(wo, "Organization_Reference", [("WID", org.wid), ("Organization_Reference_ID", org.org_ref_id)], org.name)
            osd = sub(wo, "Organization_Data")
            sub(osd, "Organization_Reference_ID", org.org_ref_id)
            sub(osd, "Organization_Code", org.code)
            sub(osd, "Organization_Name", org.name)
            ref(osd, "Organization_Type_Reference", [("Organization_Type_ID", "Supervisory")], "Supervisory")
    if g["Include_Transaction_Log_Data"]:
        tl = sub(wd_, "Transaction_Log_Entry_Data")
        for t in ts.list_terminations(ctx, w):
            ev = t.bp_event
            e = sub(tl, "Transaction_Log_Entry")
            ref(e, "Transaction_Log_Reference", [("WID", ev.wid), ("Event_ID", ev.event_id)], f"Termination: {w.display_name}")
            d = sub(e, "Transaction_Log_Data")
            sub(d, "Transaction_Log_Description", f"{bp.BP_TYPE_NAMES.get(ev.definition.bp_type)}: {w.display_name} ({STATUS_DESC[ev.status]})")
            sub(d, "Transaction_Effective_Moment").text = dt(ts.native_effective_of(t), zone)
            sub(d, "Transaction_Entry_Moment").text = dt(ev.creation_logical_at, zone)
            ref(d, "Transaction_Log_Type_Reference", [("Business_Process_Type", bp.BP_TYPE_NAMES.get(ev.definition.bp_type))])
            sub(d, "Is_Rescind_Or_Rescinded", ev.status == "RESCINDED")
            sub(d, "Is_Correction_Or_Corrected", t.current_version > 2 and ev.status == "SUCCESSFULLY_COMPLETED")
    if g["Include_User_Account"] and acc:
        ua = sub(wd_, "User_Account_Data")
        sub(ua, "User_Name", acc.user_name)


def _account_target(ctx: Ctx, ref_el) -> WorkdayAccount:
    for t, v in ids_of(ref_el):
        w = None
        if t in ("Employee_ID", "Contingent_Worker_ID"):
            w = wsvc.find_worker(ctx, t, v)
        elif t == "WID":
            w = wsvc.find_worker(ctx, "WID", v)
            if w is None:
                a = ctx.db.execute(select(WorkdayAccount).where(WorkdayAccount.tenant_id == ctx.tenant_id,
                                                                WorkdayAccount.wid == v.lower())).scalar_one_or_none()
                if a is not None:
                    w = ctx.db.get(Worker, a.worker_id)
        elif t == "WorkdayUserName":
            w = wsvc.find_worker(ctx, "USER_NAME", v)
        if w is not None and wsvc.can_see(ctx, w):
            acc = accounts.account_for(ctx, w)
            if acc is not None:
                return acc
    raise _invalid_ref(ref_el, "Role")


def get_workday_account(ctx: Ctx, req, validate_only: bool):
    _as_of(ctx, req)
    zone = _zone(ctx)
    page, count = _paging(req)
    refs_el = child(req, "Request_References")
    if refs_el is not None:
        accs = [_account_target(ctx, r) for r in children(refs_el, "Workday_Account_Reference")]
    else:
        accs = [a for a in ctx.db.execute(select(WorkdayAccount).where(WorkdayAccount.tenant_id == ctx.tenant_id)
                                          .order_by(WorkdayAccount.id)).scalars()
                if wsvc.can_see(ctx, wsvc.find_worker(ctx, "WID", ctx.db.get(Worker, a.worker_id).wid))]
    sel = accs[(page - 1) * count: page * count]
    resp = response_root("Get_Workday_Account_Response")
    _results(resp, len(accs), page, count, len(sel))
    data = sub(resp, "Response_Data")
    for a in sel:
        w = ctx.db.get(Worker, a.worker_id)
        rd = sub(data, "Workday_Account_Response_Data")
        ref(rd, "Workday_Account_Reference", _worker_ids(w), a.user_name)
        ad = sub(rd, "Workday_Account_for_Worker_Data")
        sub(ad, "User_Name", a.user_name)
        sub(ad, "Account_Disabled", a.account_disabled)
        if a.account_expires_at:
            sub(ad, "Account_Expiration_Date").text = dt(a.account_expires_at, zone)
    return resp


UNSUPPORTED_ACCOUNT_FIELDS = ("Password", "Generate_Random_Password", "Require_New_Password_at_Next_Sign_In", "Multi-factor_Authentication_Exempt",
                              "Multi-factor_Authentication_Grace_Period_Disabled", "Grace_Period_Logins_Remaining", "RBA_Exempt",
                              "Multi-factor_Authentication", "OpenID_Identifier", "OpenID_Internal_Identifier", "OpenID_Connect_Internal_Identifier")


def update_workday_account(ctx: Ctx, req, validate_only: bool):
    wr = child(req, "Worker_Reference")
    if wr is None:
        raise SoapFault("SOAP-ENV:Client.validationError", "Validation error occurred. Worker_Reference is required.",
                        [{"Message": "Non_Worker_Reference is not supported; supply Worker_Reference.", "Code": "SIM-SOAP-FIELD-UNSUPPORTED",
                          "Xpath": "/wd:Workday_Account_for_Worker_Update[1]"}])
    integ = child(wr, "Employee_Reference", "Integration_ID_Reference")
    if integ is None:
        integ = child(wr, "Contingent_Worker_Reference", "Integration_ID_Reference")
    idv = text(integ, "ID") or ""
    w = wsvc.find_worker(ctx, "WID", idv) if len(idv) == 32 else wsvc.find_worker(ctx, "ANY_NUMBER", idv)
    if w is None or not wsvc.can_see(ctx, w):
        raise SoapFault("SOAP-ENV:Client.validationError", f"Validation error occurred. Invalid worker reference '{idv}'.",
                        [{"Message": f"Invalid worker reference '{idv}'.", "Code": "SIM-VAL-INVALID-ID",
                          "Xpath": path_of(integ) if integ is not None else ""}])
    data = child(req, "Workday_Account_for_Worker_Data")
    for f in UNSUPPORTED_ACCOUNT_FIELDS:
        el = child(data, f)
        if el is not None:
            raise SoapFault("SOAP-ENV:Client.validationError", f"Validation error occurred. {f} is not supported.",
                            [{"Message": f"{f} is not supported by the simulator (passwords and MFA are out of scope).",
                              "Code": "SIM-SOAP-FIELD-UNSUPPORTED", "Xpath": path_of(el)}])
    acc = accounts.require_account(ctx, w)
    disabled = boolean(data, "Account_Disabled")
    expires = as_datetime(data, "Account_Expiration_Date", zone=_zone(ctx)) if child(data, "Account_Expiration_Date") is not None else "unchanged"
    accounts.update(ctx, acc, user_name=text(data, "User_Name"), disabled=disabled, expires_at=expires, action="ACCOUNT_UPDATED")
    if validate_only:
        raise ValidateOnlyRollback(None)
    return None


# ------------------------------------------------------------------ Integrations
def get_event_detail(ctx: Ctx, req, validate_only: bool):
    zone = _zone(ctx)
    crit = child(req, "Request_Criteria")
    no_hist = boolean(crit, "Exclude_Process_History_Data", default=False)
    no_rem = boolean(crit, "Exclude_Remaining_Step_Data", default=False)
    evs = [resolve_event(ctx, r) for r in children(child(req, "Request_References"), "Event_Reference")]
    page, count = _paging(req)
    sel = evs[(page - 1) * count: page * count]
    resp = response_root("Get_Event_Details_Response")
    _results(resp, len(evs), page, count, len(sel))
    data = sub(resp, "Response_Data")
    alias = ctx.tenant.tenant_alias
    for ev in sel:
        e = sub(data, "Event")
        event_ref(e, "Event_Reference", ev)
        d = sub(e, "Event_Detail_Data")
        sub(d, "Creation_Date").text = dt(ev.creation_logical_at, zone)
        if ev.due_date:
            sub(d, "Due_Date", ev.due_date)
        if ev.completed_logical_at:
            sub(d, "Completed_Date").text = dt(ev.completed_logical_at, zone)
        term = ts.get_by_event(ctx, ev)
        if term is not None:
            ref(d, "Event_Category_Reference", [("WID", term.reason.wid), ("Termination_Subcategory_ID", term.reason.reason_ref_id)], term.reason.name)
        ref(d, "Event_State_Reference", [("WID", det_wid(alias, "bpstatus", ev.status))], STATUS_DESC[ev.status])
        ref(d, "Event_Target_Reference", _worker_ids(ev.subject), ev.subject.display_name)
        ref(d, "Initiating_Person_Reference", [("WID", det_wid(alias, "initiator", ev.initiator_ref))], ev.initiator_ref)
        for st in ev.steps:
            if st.status == "AWAITING_ACTION":
                at = sub(d, "Awaiting_Task_Data")
                ref(at, "Task_Reference", [("WID", st.wid)], st.name)
                if st.created_logical_at:
                    sub(at, "Assignment_Date").text = dt(st.created_logical_at, zone)
                if st.due_date:
                    sub(at, "Due_Date", st.due_date)
                for w in bp.active_assignees(st):
                    ref(at, "Awaiting_Person_Reference", [("WID", w.wid)], w.display_name)
        if not no_hist:
            for st in ev.steps:
                if st.status in ("COMPLETED", "DENIED", "SENT_BACK", "ERROR"):
                    h = sub(d, "Process_History_Data")
                    ws = sub(h, "Workflow_Step")
                    ref(ws, "Workflow_Step_Reference", [("WID", st.definition_step.wid)], st.name)
                    ref(h, "Status_Reference", [("WID", det_wid(alias, "stepstatus", st.status))], bp.STEP_STATUS_DESCRIPTOR[st.status])
                    if st.completed_logical_at:
                        sub(h, "Completed_Date").text = dt(st.completed_logical_at, zone)
                    if st.due_date:
                        sub(h, "Due_Date", st.due_date)
        if not no_rem:
            for st in ev.steps:
                if st.status == "NOT_STARTED":
                    rp = sub(d, "Remaining_Process_Data")
                    ws = sub(rp, "Workflow_Step")
                    ref(ws, "Workflow_Step_Reference", [("WID", st.definition_step.wid)], st.name)
    return resp


def _bp_event_action(ctx: Ctx, req, action: str, resp_name: str, policy: str):
    ev = resolve_event(ctx, child(req, "Event_Reference"))
    require_bp(ctx.principal, ev.definition.bp_type, policy)
    comment = None
    for dn in ("Cancel_Business_Process_Data", "Rescind_Business_Process_Data", "Approve_Business_Process_Data", "Deny_Business_Process_Data"):
        if child(req, dn) is not None:
            comment = text(req, dn, "Comment")
    if action == "cancel":
        ev = bp.cancel(ctx, ev, comment, soap=True)
    elif action == "rescind":
        ev = bp.rescind(ctx, ev, comment)
    else:
        st = bp.current_step(ev)
        if st is None or ev.status != "IN_PROGRESS":
            raise DomainError("SIM-BP-STEP-NOT-AWAITING", "The business process has no step awaiting action.", 400, kind="validation",
                              xpath="/wd:Event_Reference[1]")
        ev = bp.approve(ctx, st.wid, comment) if action == "approve" else bp.deny(ctx, st.wid, comment)
    resp = response_root(resp_name)
    event_ref(resp, "Event_Reference", ev)
    return resp


def cancel_business_process(ctx, req, vo):
    return _bp_event_action(ctx, req, "cancel", "Cancel_Business_Process_Response", "CANCEL")


def rescind_business_process(ctx, req, vo):
    return _bp_event_action(ctx, req, "rescind", "Rescind_Business_Process_Response", "RESCIND")


def approve_business_process(ctx, req, vo):
    return _bp_event_action(ctx, req, "approve", "Approve_Business_Process_Response", "APPROVE")


def deny_business_process(ctx, req, vo):
    return _bp_event_action(ctx, req, "deny", "Deny_Business_Process_Response", "APPROVE")


def send_back_business_process(ctx: Ctx, req, vo):
    ev = resolve_event(ctx, child(req, "Event_Reference"))
    require_bp(ctx.principal, ev.definition.bp_type, "APPROVE")
    data = child(req, "Send_Back_Business_Process_Data")
    target = (text(data, "Business_Process_Step_ID") or "").strip().lower()
    cur = bp.current_step(ev)
    if cur is None or ev.status != "IN_PROGRESS":
        raise DomainError("SIM-BP-STEP-NOT-AWAITING", "The business process has no step awaiting action.", 400, kind="validation")
    to = next((s for s in ev.steps if target in (s.wid, s.definition_step.wid, s.step_order.lower())), None)
    if to is None:
        raise validation("SIM-BP-INVALID-SEND-BACK", "Business_Process_Step_ID must identify an earlier completed step (step WID or step order).",
                         xpath="/wd:Send_Back_Business_Process_Request[1]/wd:Send_Back_Business_Process_Data[1]/wd:Business_Process_Step_ID[1]")
    ev = bp.send_back(ctx, cur.wid, to.wid, text(data, "Comment") or "")
    resp = response_root("Send_Back_Business_Process_Response")
    event_ref(resp, "Event_Reference", ev)
    return resp


def reassign_business_process_step(ctx: Ctx, req, vo):
    rr = child(req, "Event_Record_Reference")
    step = None
    for t, v in ids_of(rr):
        if t in ("WID", "IID"):
            try:
                step = bp.get_step(ctx, v)
                break
            except DomainError:
                continue
    if step is None:
        raise _invalid_ref(rr, "Unique_Identifier")
    ev = bp.get_event(ctx, pk=step.event_id)
    if not wsvc.can_see(ctx, ev.subject) or not ctx.principal.has_bp(ev.definition.bp_type, "VIEW"):
        raise _invalid_ref(rr, "Unique_Identifier")
    require_bp(ctx.principal, ev.definition.bp_type, "REASSIGN")
    data = child(req, "Reassign_Business_Process_Step_Data")
    to = resolve_worker(ctx, child(data, "Reassign_To_Reference"), ("WID", "Employee_ID", "Contingent_Worker_ID"), "Role")
    frm_el = child(data, "Reassign_From_Reference")
    st = next(s for s in ev.steps if s.id == step.id)
    current_ids = {c.id for c in bp.active_assignees(st)}
    if frm_el is not None:
        frm = [resolve_worker(ctx, frm_el, ("WID", "Employee_ID", "Contingent_Worker_ID"), "Role")]
    else:
        frm = [w for w in bp.active_assignees(st) if w.id != to.id]
    frm = [w for w in frm if w.id in current_ids]
    bp.reassign(ctx, st.wid, [to] if to.id not in current_ids else [], frm, text(data, "Reason"))
    resp = response_root("Reassign_Business_Process_Step_Response")
    ref(resp, "Event_Record_Reference", [("WID", st.wid)], st.name)
    return resp


def _import(ctx: Ctx, ref_el) -> ImportProcess:
    for t, v in ids_of(ref_el):
        try:
            if t == "WID":
                return imp_svc.get(ctx, v)
            if t == "Background_Process_Instance_ID":
                return imp_svc.get_by_background_id(ctx, v)
        except DomainError:
            continue
    raise _invalid_ref(ref_el, "Web_Service_Background_Process_Runtime")


def get_import_processes(ctx: Ctx, req, vo):
    zone = _zone(ctx)
    imp = _import(ctx, child(req, "Request_References", "Import_Process_Reference"))
    resp = response_root("Get_Import_Processes_Response")
    _results(resp, 1, 1, 1, 1)
    data = sub(resp, "Response_Data")
    ip = sub(data, "Import_Process")
    ref(ip, "Import_Process_Reference", [("WID", imp.wid), ("Background_Process_Instance_ID", imp.background_process_id)],
        f"Import Terminate Employee {imp.background_process_id}")
    d = sub(ip, "Import_Process_Data")
    sub(d, "Process_Description", f"Import Terminate Employee ({imp.total_items} items; {imp.processed_items} processed; {imp.failed_items} failed)"
        + (f" - {imp.pause_reason}" if imp.pause_reason else ""))
    pct = int(imp.processed_items * 100 / imp.total_items) if imp.total_items else 100
    sub(d, "Percent_Complete", pct)
    if imp.completed_logical_at:
        sub(d, "Process_Completed_DateTime").text = dt(imp.completed_logical_at, zone)
    ref(d, "Import_Header_Reference", [("WID", imp.header_wid)])
    st = IMPORT_STATUS.get(imp.status, imp.status)
    ref(d, "Status_Reference", [("Background_Process_Instance_Status_ID", st)], st.replace("_", " "))
    sub(d, "Has_Messages", bool(imp_svc.messages(ctx, imp)))
    sub(d, "Validate_Only", imp.validate_only)
    return resp


def get_import_process_messages(ctx: Ctx, req, vo):
    zone = _zone(ctx)
    imp = _import(ctx, child(req, "Request_Criteria", "Import_Process_Reference"))
    page, count = _paging(req)
    msgs = imp_svc.messages(ctx, imp)
    sel = msgs[(page - 1) * count: page * count]
    resp = response_root("Get_Import_Process_Messages_Response")
    _results(resp, len(msgs), page, count, len(sel))
    data = sub(resp, "Response_Data")
    for m in sel:
        im = sub(data, "Import_Process_Message")
        ref(im, "Import_Process_Message_Reference", [("WID", m.wid)])
        d = sub(im, "Import_Process_Message_Data")
        sub(d, "Timestamp").text = dt(m.logical_at, zone)
        sub(d, "Severity", m.severity.title())
        sub(d, "Message_Summary", m.message[:2000])
        if m.line_number is not None:
            sub(d, "Line_Number", m.line_number)
        if m.item_id:
            it = ctx.db.get(ImportItem, m.item_id)
            if it:
                sub(d, "Line_Identifier", it.worker_ref)
        sub(d, "Code", m.code)
    return resp


HANDLERS = {
    "Terminate_Employee": (terminate_employee, "soap_put"), "Import_Terminate_Employee": (import_terminate_employee, "soap_put"),
    "End_Contingent_Worker_Contract": (end_contingent_worker_contract, "soap_put"), "Get_Workers": (get_workers, "soap_get"),
    "Get_Workday_Account": (get_workday_account, "soap_get"), "Update_Workday_Account": (update_workday_account, "soap_put"),
    "Get_Event_Detail": (get_event_detail, "soap_get"), "Cancel_Business_Process": (cancel_business_process, "soap_put"),
    "Rescind_Business_Process": (rescind_business_process, "soap_put"),
    "Reassign_Business_Process_Step": (reassign_business_process_step, "soap_put"),
    "Approve_Business_Process": (approve_business_process, "soap_put"), "Deny_Business_Process": (deny_business_process, "soap_put"),
    "Send_Back_Business_Process": (send_back_business_process, "soap_put"), "Get_Import_Processes": (get_import_processes, "soap_get"),
    "Get_Import_Process_Messages": (get_import_process_messages, "soap_get"),
}
