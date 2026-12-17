"""SOAP 1.1 endpoint /ccx/service/{tenant}/{Service}/v47.1 (document/literal; operation chosen from the Body root; no SOAPAction)."""
import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import DomainError
from app.core.logging import log
from app.models import Tenant
from app.security import ratelimit
from app.security.principal import require_domain
from app.services import audit, faults
from app.services.context import Ctx
from app.soap import schema
from app.soap.handlers import HANDLERS, ValidateOnlyRollback
from app.soap.wssec import authenticate
from app.soap.xml import SOAP11, SOAP12, WD, SoapFault, envelope, fault_envelope, from_domain, parse

logger = logging.getLogger("wdsim.soap")
router = APIRouter(tags=["soap"])
MAX_BODY, MAX_IMPORT_BODY = 10 * 1024 * 1024, 25 * 1024 * 1024
XML_CT = "text/xml; charset=utf-8"


def _fault(f: SoapFault) -> Response:
    return Response(fault_envelope(f), status_code=500, media_type=XML_CT)


@router.get("/ccx/service/{tenant_alias}/{service_name}/{version}")
def wsdl(tenant_alias: str, service_name: str, version: str, request: Request, db: Session = Depends(get_db)):
    if "wsdl" not in {k.lower() for k in request.query_params.keys()}:
        return Response("Use POST for SOAP requests or ?wsdl for the WSDL.", status_code=405, media_type="text/plain")
    svc = schema.service(service_name)
    t = db.execute(select(Tenant).where(Tenant.tenant_alias == tenant_alias)).scalar_one_or_none()
    if svc is None or version != schema.VERSION or t is None:
        return Response("Not found", status_code=404, media_type="text/plain")
    base = get_settings().public_base_url.rstrip("/") if get_settings().public_base_url else str(request.base_url).rstrip("/")
    return Response(schema.subset_wsdl(svc, f"{base}/ccx/service/{tenant_alias}/{service_name}/{version}"), media_type=XML_CT)


@router.post("/ccx/service/{tenant_alias}/{service_name}/{version}")
async def soap_endpoint(tenant_alias: str, service_name: str, version: str, request: Request, db: Session = Depends(get_db)):
    rid = request.state.request_id
    ctype = (request.headers.get("content-type") or "").lower()
    if "application/soap+xml" in ctype:
        return _fault(SoapFault("SOAP-ENV:Client.validationError", "SOAP 1.2 is not supported; use SOAP 1.1 (text/xml).",
                                [{"Message": "SOAP 1.2 is not supported.", "Code": "SIM-SOAP-VERSION-UNSUPPORTED"}]))
    svc = schema.service(service_name)
    if svc is None:
        return _fault(SoapFault("SOAP-ENV:Client.validationError", f"Unknown or unsupported service '{service_name}'.",
                                [{"Message": f"Service {service_name} is not implemented by the simulator.", "Code": "SIM-SOAP-SERVICE-UNSUPPORTED"}]))
    if version != schema.VERSION:
        return _fault(SoapFault("SOAP-ENV:Client.validationError", f"Unsupported version '{version}'.",
                                [{"Message": f"Only {schema.VERSION} is supported.", "Code": "SIM-SOAP-VERSION-UNSUPPORTED"}]))
    limit = MAX_IMPORT_BODY if service_name == "Staffing" else MAX_BODY
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > limit:
        return Response("Request entity too large", status_code=413, media_type="text/plain")
    body = await request.body()
    if len(body) > limit:
        return Response("Request entity too large", status_code=413, media_type="text/plain")
    try:
        env = parse(body)
        if env.tag == f"{{{SOAP12}}}Envelope":
            raise SoapFault("SOAP-ENV:Client.validationError", "SOAP 1.2 is not supported; use SOAP 1.1.",
                            [{"Message": "SOAP 1.2 envelope namespace received.", "Code": "SIM-SOAP-VERSION-UNSUPPORTED"}])
        if env.tag != f"{{{SOAP11}}}Envelope":
            raise SoapFault("SOAP-ENV:Client.validationError", "Not a SOAP 1.1 envelope.",
                            [{"Message": "Root element must be soapenv:Envelope.", "Code": "SIM-SOAP-MALFORMED"}])
        tenant, principal = authenticate(db, env, tenant_alias, request.headers.get("authorization"), rid)
        body_el = env.find(f"{{{SOAP11}}}Body")
        req = next((c for c in (body_el if body_el is not None else []) if isinstance(c.tag, str)), None)
        if req is None or not req.tag.startswith(f"{{{WD}}}"):
            raise SoapFault("SOAP-ENV:Client.validationError", "The SOAP Body must contain one urn:com.workday/bsvc request element.",
                            [{"Message": "Missing request element.", "Code": "SIM-SOAP-MALFORMED"}])
        root_name = req.tag.split("}", 1)[1]
        op = svc.by_request.get(root_name)
        if op is None or op not in HANDLERS or op not in schema.IMPLEMENTED[service_name]:
            raise SoapFault("SOAP-ENV:Client.validationError", f"Operation for element '{root_name}' is not supported by {service_name}.",
                            [{"Message": f"Unsupported operation element {root_name}.", "Code": "SIM-SOAP-OPERATION-UNSUPPORTED"}])
        v = req.get(f"{{{WD}}}version")
        if v is not None and v != schema.VERSION:
            raise SoapFault("SOAP-ENV:Client.validationError", f"Unsupported wd:version '{v}'.",
                            [{"Message": f"wd:version must be {schema.VERSION}.", "Code": "SIM-SOAP-VERSION-UNSUPPORTED"}])
        errs = svc.validate(req)
        if errs:
            raise SoapFault("SOAP-ENV:Client.validationError", f"Validation error occurred. {errs[0][0]}",
                            [{"Message": m, "Xpath": p, "Code": "SIM-SOAP-SCHEMA"} for m, p in errs[:20]])
        id_issues = svc.id_type_violations(req)
        if id_issues:
            raise SoapFault("SOAP-ENV:Client.validationError", f"Validation error occurred. {id_issues[0]}",
                            [{"Message": m, "Code": "SIM-SOAP-ID-TYPE"} for m in id_issues[:20]])
        handler, mode = HANDLERS[op]
        ctx = Ctx(db=db, tenant=tenant, actor_type=principal.actor_type, actor_ref=principal.actor_ref, surface="SOAP", request_id=rid,
                  correlation_id=request.state.correlation_id,
                  external_request_id=(request.headers.get("wd-external-request-id") or "")[:50] or None, principal=principal)
        ratelimit.check(f"soap:{principal.actor_ref}", 600)
        try:
            require_domain(principal, f"soap.{op}", mode)
        except DomainError as e:
            audit.record_independent(tenant_id=tenant.id, actor_type=ctx.actor_type, actor_ref=ctx.actor_ref, surface="SOAP",
                                     action=f"SOAP_{op.upper()}_DENIED", outcome="DENIED", request_id=rid, after={"code": e.code})
            raise
        rule = faults.evaluate(ctx, "SOAP", op, {"tenant": tenant_alias})
        faults.raise_pre(rule, soap=True)
        validate_only = request.headers.get("x-validate-only") == "1"
        try:
            out = handler(ctx, req, validate_only)
        except ValidateOnlyRollback as vo:
            db.rollback()
            return Response(envelope(vo.response), media_type=XML_CT)
        if mode == "soap_put":
            if rule is not None and rule.mode == "SUCCESS_NO_MUTATION":
                db.rollback()
                return Response(envelope(out), media_type=XML_CT)
            db.commit()
            if rule is not None and rule.mode == "TIMEOUT_AFTER_COMMIT":
                return Response("Gateway Timeout (injected after commit; the change WAS applied)", status_code=504, media_type="text/plain")
        else:
            db.rollback()
        if rule is not None and rule.mode == "MALFORMED_RESPONSE":
            return Response(b"<env:Envelope xmlns:env=\"http://schemas.xmlsoap.org/soap/envelope/\"><env:Body><wd:", media_type=XML_CT)
        log(logger, logging.INFO, "soap op", request_id=rid, op=op, tenant=tenant_alias, actor=principal.actor_ref)
        return Response(envelope(out), media_type=XML_CT)
    except SoapFault as f:
        db.rollback()
        return _fault(f)
    except DomainError as e:
        db.rollback()
        return _fault(from_domain(e))
    except Exception:  # noqa: BLE001 - logged with request id and returned as a SOAP Server fault (never swallowed silently)
        db.rollback()
        logger.exception("soap unhandled error request_id=%s", rid)
        return _fault(SoapFault("SOAP-ENV:Server.error", "An unexpected error occurred.",
                                processing={"Detail_Message": f"Unexpected error (request {rid}).", "Code": "SIM-INTERNAL"}))
