"""Native Workday REST representations (shapes from the archived staffing/common/businessProcess specs; contract section 6)."""
from datetime import date

from app.api.common import iso, iso_ms
from app.core.ids import det_wid
from app.models import BpEvent, BpEventStep, Worker, WorkerJob
from app.services import bp_engine as bp, workers as wsvc


def ref(id_: str, descriptor: str, href: str | None = None, **extra) -> dict:
    d = {"id": id_, "descriptor": descriptor}
    if href:
        d["href"] = href
    d.update(extra)
    return d


def _static_wid(ctx, *parts) -> str:
    return det_wid(ctx.tenant.tenant_alias, *parts)


def job_core(ctx, job: WorkerJob) -> dict:
    pos = job.position
    loc = pos.location
    org = pos.sup_org
    return {"id": job.wid, "descriptor": pos.business_title, "Position_ID": pos.position_id, "businessTitle": pos.business_title,
            "jobType": {"descriptor": pos.job_type, "Job_Type_Name_ID": pos.job_type},
            "jobProfile": {"id": _static_wid(ctx, "jobprofile", pos.job_profile_id), "descriptor": pos.job_profile_name,
                           "Job_Profile_ID": pos.job_profile_id},
            "location": {"id": loc.wid, "descriptor": loc.name, "Location_ID": loc.location_id,
                         "country": {"id": _static_wid(ctx, "country", loc.country_code), "descriptor": loc.country_name}},
            "supervisoryOrganization": {"id": org.wid, "descriptor": org.name, "Organization_Reference_ID": org.org_ref_id}}


def worker_data(ctx, w: Worker) -> dict:
    now = ctx.now()
    pj = wsvc.primary_job(w, now)
    d = {"id": w.wid, "descriptor": w.display_name, "workerId": w.worker_number,
         "workerType": {"id": _static_wid(ctx, "workertype", w.worker_type),
                        "descriptor": "Employee" if w.worker_type == "EMPLOYEE" else "Contingent Worker"},
         "person": {"id": w.person_wid, **({"email": w.work_email} if w.work_email else {}), **({"phone": w.work_phone} if w.work_phone else {})}}
    if pj is not None:
        d["primaryJob"] = job_core(ctx, pj)
    d["additionalJobs"] = [job_core(ctx, j) for j in wsvc.additional_jobs(w, now)]
    return d


def job_data(ctx, job: WorkerJob) -> dict:
    w = job.worker if hasattr(job, "worker") and job.worker is not None else ctx.db.get(Worker, job.worker_id)
    return {**job_core(ctx, job), "worker": {"id": w.wid, "descriptor": w.display_name}}


def worker_profile(ctx, w: Worker) -> dict:
    now = ctx.now()
    pj = wsvc.primary_job(w, now)
    managed = wsvc.orgs_managed_by(ctx, w)
    base = f"/common/v1/workers/{w.wid}"
    d = {"id": w.wid, "descriptor": w.display_name, "href": base}
    if w.work_email:
        d["primaryWorkEmail"] = w.work_email
    if w.work_phone:
        d["primaryWorkPhone"] = w.work_phone
    if pj:
        d["businessTitle"] = pj.position.business_title
        d["location"] = ref(pj.position.location.wid, pj.position.location.name)
        org = pj.position.sup_org
        d["primarySupervisoryOrganization"] = ref(org.wid, org.name, f"/common/v1/supervisoryOrganizations/{org.wid}")
    d["isManager"] = bool(managed)
    d["yearsOfService"] = max(0, (now.date() - w.hire_date).days // 365)  # archived OAS: integer
    d["supervisoryOrganizationsManaged"] = f"{base}/supervisoryOrganizationsManaged"
    return d


def worker_summary(ctx, w: Worker) -> dict:
    p = worker_profile(ctx, w)
    keep = ("id", "descriptor", "href", "businessTitle", "isManager", "primaryWorkEmail", "primaryWorkPhone", "primarySupervisoryOrganization")
    return {k: p[k] for k in keep if k in p}


def org_summary(ctx, org) -> dict:
    d = {"id": org.wid, "descriptor": org.name, "href": f"/common/v1/supervisoryOrganizations/{org.wid}", "name": org.name, "code": org.code}
    if org.manager_worker_id:
        m = ctx.db.get(Worker, org.manager_worker_id)
        d["manager"] = ref(m.wid, m.display_name, f"/common/v1/workers/{m.wid}")
    d["workers"] = f"/common/v1/supervisoryOrganizations/{org.wid}/workers"
    return d


# ------------------------------------------------------------------ business process
def event_descriptor(ev: BpEvent) -> str:
    s = ev.subject
    return f"{bp.BP_TYPE_NAMES.get(ev.definition.bp_type, ev.definition.bp_type)}: {s.display_name} ({s.worker_number})"


def event_details(ctx, ev: BpEvent) -> dict:
    s = ev.subject
    d = {"id": ev.wid, "descriptor": event_descriptor(ev),
         "overallBusinessProcess": ref(ev.definition.wid, bp.BP_TYPE_NAMES.get(ev.definition.bp_type, ev.definition.bp_type)),
         "status": ref(_static_wid(ctx, "bpstatus", ev.status), bp.STATUS_DESCRIPTOR[ev.status]),
         "for": ref(s.wid, s.display_name),
         "initiator": ref(_static_wid(ctx, "initiator", ev.initiator_ref), ev.initiator_ref),
         "effectiveDate": iso(ev.effective_date), "creationDate": iso(ev.creation_logical_at.date()),
         "subBusinessProcesses": []}
    if ev.due_date:
        d["dueDate"] = iso(ev.due_date)
    if ev.completed_logical_at:
        d["completedDate"] = iso_ms(ev.completed_logical_at)
    return d


def _person(w: Worker) -> dict:
    return ref(w.wid, w.display_name)


def step_in_progress(ctx, st: BpEventStep) -> dict:
    return {"id": st.wid, "descriptor": st.name, "status": ref(_static_wid(ctx, "stepstatus", st.status), bp.STEP_STATUS_DESCRIPTOR[st.status]),
            "awaitingPersons": [_person(w) for w in bp.active_assignees(st)], "creationDate": iso(st.created_logical_at),
            "dueDate": iso(st.due_date), "order": st.step_order, "anonymous": False,
            "businessProcessStep": ref(st.definition_step.wid, st.name)}


def step_completed(ctx, ev: BpEvent, st: BpEventStep) -> dict:
    d = {"id": st.wid, "descriptor": st.name, "order": st.step_order,
         "status": ref(_static_wid(ctx, "stepstatus", st.status), bp.STEP_STATUS_DESCRIPTOR[st.status]),
         "event": ref(ev.wid, event_descriptor(ev)), "creationDate": iso(st.created_logical_at), "completedDate": iso(st.completed_logical_at),
         "dueDate": iso(st.due_date)}
    actor = st.completed_by_ref or "system"
    actor_ref = {"id": _static_wid(ctx, "actor", actor), "descriptor": actor}  # archived OAS requires id on instance references
    if st.completed_by_ref:
        d["completedByPerson"] = actor_ref
    if st.comment:
        d["comments"] = [{"commentDate": iso(st.completed_logical_at), "person": actor_ref, "comment": st.comment}]
    return d


def step_remaining(ctx, st: BpEventStep) -> dict:
    days = st.definition_step.due_days
    # archived OAS: `step` is Text (alternate step name) and `dueDate` is an instance reference to the definition's due-date rule
    return {"id": st.wid, "descriptor": st.name, "step": st.name, "order": st.step_order,
            "stepType": ref(_static_wid(ctx, "steptype", st.step_type), st.step_type.title()),
            "completionStep": st.step_type == "SERVICE",
            "dueDate": ref(_static_wid(ctx, "duerule", str(days)), f"{days} day(s) after the step is reached"),
            "groups": [ref(_static_wid(ctx, "role", st.definition_step.assignee_rule or ""), (st.definition_step.assignee_rule or "").replace("ROLE:", ""))]
            if st.definition_step.assignee_rule else []}


def event_step_summary(ctx, ev: BpEvent, st: BpEventStep) -> dict:
    return {"id": st.wid, "descriptor": st.name, "event": ref(ev.wid, event_descriptor(ev)),
            "status": ref(_static_wid(ctx, "stepstatus", st.status), bp.STEP_STATUS_DESCRIPTOR[st.status]),
            "stepType": ref(_static_wid(ctx, "steptype", st.step_type), st.step_type.title()),
            "creationDate": iso(st.created_logical_at), "dueDate": iso(st.due_date),
            "awaitingPersons": [_person(w) for w in bp.active_assignees(st)]}


def event_step_view(ctx, ev: BpEvent, st: BpEventStep) -> dict:
    return {**event_step_summary(ctx, ev, st), "order": st.step_order, "businessProcess": ref(ev.definition.wid, bp.BP_TYPE_NAMES.get(ev.definition.bp_type, "")),
            "eventStatus": ref(_static_wid(ctx, "bpstatus", ev.status), bp.STATUS_DESCRIPTOR[ev.status]),
            **({"comments": [{"commentDate": iso(st.completed_logical_at or st.created_logical_at),
                               "person": {"id": _static_wid(ctx, "actor", st.completed_by_ref or "system"),
                                          "descriptor": st.completed_by_ref or "system"}, "comment": st.comment}]} if st.comment else {})}


def event_status_ref(ctx, ev: BpEvent) -> dict:
    return ref(_static_wid(ctx, "bpstatus", ev.status), bp.STATUS_DESCRIPTOR[ev.status])


def parse_day(v: str | None, field: str) -> date | None:
    from app.core.errors import validation
    if not v:
        return None
    try:
        return date.fromisoformat(v[:10])
    except ValueError:
        raise validation("SIM-VAL-DATE", f"{field} must be YYYY-MM-DD.", field)
