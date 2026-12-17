"""Safe XML parsing and small helpers for building/reading wd: documents."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from lxml import etree

from app.core.errors import DomainError

SOAP11 = "http://schemas.xmlsoap.org/soap/envelope/"
SOAP12 = "http://www.w3.org/2003/05/soap-envelope"
WD = "urn:com.workday/bsvc"
WSSE = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
PW_TEXT = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText"
NSMAP = {"wd": WD}


class SoapFault(Exception):
    def __init__(self, faultcode: str, faultstring: str, errors: list[dict] | None = None, processing: dict | None = None):
        self.faultcode, self.faultstring, self.errors, self.processing = faultcode, faultstring, errors or [], processing


def parse(body: bytes) -> etree._Element:
    head = body[:2048].lower()
    if b"<!doctype" in head or b"<!entity" in body.lower():
        raise SoapFault("SOAP-ENV:Client.validationError", "DTDs and entity declarations are not allowed.",
                        [{"Message": "DTDs are not allowed.", "Code": "SIM-SOAP-DTD-FORBIDDEN"}])
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False, remove_comments=True)
    try:
        return etree.fromstring(body, parser)
    except etree.XMLSyntaxError as e:
        raise SoapFault("SOAP-ENV:Client.validationError", "Malformed XML.", [{"Message": f"Malformed XML: {e.msg}", "Code": "SIM-SOAP-MALFORMED"}])


def q(name: str) -> str:
    return f"{{{WD}}}{name}"


def sub(parent, name: str, text=None, **attrs):
    el = etree.SubElement(parent, q(name))
    for k, v in attrs.items():
        if v is not None:
            el.set(q(k), str(v))
    if text is not None:
        el.text = fmt(text)
    return el


def fmt(v) -> str:
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, datetime):
        raise ValueError("use dt() for datetimes")
    if isinstance(v, date):
        return v.isoformat()
    return str(v)


def dt(v: datetime, zone: str) -> str:
    """xsd:dateTime in the profile's SOAP zone with explicit offset and milliseconds."""
    local = v.astimezone(ZoneInfo(zone))
    off = local.strftime("%z")
    return local.strftime("%Y-%m-%dT%H:%M:%S.") + f"{local.microsecond // 1000:03d}" + f"{off[:3]}:{off[3:]}"


def ref(parent, name: str, ids: list[tuple[str, str]], descriptor: str | None = None):
    el = sub(parent, name, Descriptor=descriptor)
    for t, v in ids:
        i = etree.SubElement(el, q("ID"))
        i.set(q("type"), t)
        i.text = v
    return el


def child(el, *path: str):
    cur = el
    for p in path:
        if cur is None:
            return None
        cur = cur.find(q(p))
    return cur


def children(el, name: str) -> list:
    return [] if el is None else el.findall(q(name))


def text(el, *path: str) -> str | None:
    c = child(el, *path)
    return c.text.strip() if c is not None and c.text is not None else None


def boolean(el, *path: str, default: bool | None = None) -> bool | None:
    v = text(el, *path)
    if v is None:
        return default
    return v in ("1", "true")


def as_date(el, *path: str, xpath: str = "") -> date | None:
    v = text(el, *path)
    if v is None:
        return None
    try:
        return date.fromisoformat(v[:10])
    except ValueError:
        raise SoapFault("SOAP-ENV:Client.validationError", "Invalid date.", [{"Message": f"Invalid date '{v}'.", "Xpath": xpath, "Code": "SIM-VAL-DATE"}])


def as_datetime(el, *path: str, zone: str) -> datetime | None:
    v = text(el, *path)
    if v is None:
        return None
    d = datetime.fromisoformat(v.replace("Z", "+00:00"))
    if d.tzinfo is None:
        d = d.replace(tzinfo=ZoneInfo(zone))
    return d.astimezone(timezone.utc)


def ids_of(ref_el) -> list[tuple[str, str]]:
    if ref_el is None:
        return []
    return [(i.get(q("type")) or "", (i.text or "").strip()) for i in ref_el.findall(q("ID"))]


def path_of(el) -> str:
    parts = []
    cur = el
    while cur is not None and isinstance(cur.tag, str) and cur.tag.startswith(f"{{{WD}}}"):
        par = cur.getparent()
        idx = 1
        if par is not None:
            same = [c for c in par if c.tag == cur.tag]
            idx = same.index(cur) + 1
        parts.append(f"wd:{etree.QName(cur).localname}[{idx}]")
        cur = par
    return "/" + "/".join(reversed(parts))


def envelope(body_child=None) -> bytes:
    env = etree.Element(f"{{{SOAP11}}}Envelope", nsmap={"env": SOAP11})
    body = etree.SubElement(env, f"{{{SOAP11}}}Body")
    if body_child is not None:
        body.append(body_child)
    return etree.tostring(env, xml_declaration=True, encoding="UTF-8")


def response_root(name: str) -> etree._Element:
    el = etree.Element(q(name), nsmap={"wd": WD})
    el.set(q("version"), "v47.1")
    return el


def fault_envelope(f: SoapFault) -> bytes:
    env = etree.Element(f"{{{SOAP11}}}Envelope", nsmap={"SOAP-ENV": SOAP11})
    body = etree.SubElement(env, f"{{{SOAP11}}}Body")
    fault = etree.SubElement(body, f"{{{SOAP11}}}Fault", nsmap={"wd": WD})
    etree.SubElement(fault, "faultcode").text = f.faultcode
    etree.SubElement(fault, "faultstring").text = f.faultstring
    if f.errors or f.processing:
        detail = etree.SubElement(fault, "detail")
        if f.errors:
            vf = etree.SubElement(detail, q("Validation_Fault"))
            for e in f.errors:
                ve = etree.SubElement(vf, q("Validation_Error"))
                for k in ("Message", "Detail_Message", "Xpath", "Code"):
                    if e.get(k):
                        etree.SubElement(ve, q(k)).text = e[k]
        if f.processing:
            pf = etree.SubElement(detail, q("Processing_Fault"))
            for k in ("Detail_Message", "Code"):
                if f.processing.get(k):
                    etree.SubElement(pf, q(k)).text = f.processing[k]
    return etree.tostring(env, xml_declaration=True, encoding="UTF-8")


def from_domain(e: DomainError, xpath: str | None = None) -> SoapFault:
    if e.status == 401:
        return SoapFault("SOAP-ENV:Client.authenticationError", "invalid username or password")
    if e.kind in ("processing", "unavailable", "rate", "throttled") or e.status >= 500 or e.status == 429:
        return SoapFault("SOAP-ENV:Server.error", e.message, processing={"Detail_Message": e.message, "Code": e.code})
    msg = e.message
    return SoapFault("SOAP-ENV:Client.validationError", f"Validation error occurred. {msg}",
                     [{"Message": msg, "Detail_Message": e.detail or msg, "Xpath": e.xpath or xpath or "", "Code": e.code}])
