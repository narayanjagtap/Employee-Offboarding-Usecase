"""Archived Workday WSDL (v47.1) loading: compiled XSD, operation map, ID-type enumerations, subset WSDL generation.

XSD validation enforces element structure, order, cardinality and simple types. Workday declares the allowed ID/@wd:type values
in xsd:appinfo (wd:enumeration), which XSD processors do not enforce - those are checked separately by `check_id_types`.
"""
import copy
import threading
from functools import lru_cache
from pathlib import Path

from lxml import etree

from app.core.config import get_settings

WSDL_NS = "http://schemas.xmlsoap.org/wsdl/"
XSD_NS = "http://www.w3.org/2001/XMLSchema"
SOAPBIND_NS = "http://schemas.xmlsoap.org/wsdl/soap/"
WD = "urn:com.workday/bsvc"
VERSION = "v47.1"

IMPLEMENTED: dict[str, list[str]] = {
    "Staffing": ["Terminate_Employee", "Import_Terminate_Employee", "End_Contingent_Worker_Contract"],
    "Human_Resources": ["Get_Workers", "Get_Workday_Account", "Update_Workday_Account"],
    "Integrations": ["Get_Event_Detail", "Cancel_Business_Process", "Rescind_Business_Process", "Reassign_Business_Process_Step",
                     "Get_Import_Processes", "Get_Import_Process_Messages", "Approve_Business_Process", "Deny_Business_Process",
                     "Send_Back_Business_Process"],
}
_lock = threading.Lock()


class Service:
    def __init__(self, name: str, path: Path):
        self.name = name
        parser = etree.XMLParser(huge_tree=True, resolve_entities=False, no_network=True)
        self.doc = etree.parse(str(path), parser)
        root = self.doc.getroot()
        self.schema_el = root.find(f".//{{{XSD_NS}}}schema")
        self._schema: etree.XMLSchema | None = None
        msgs = {m.get("name"): [p.get("element") for p in m.findall(f"{{{WSDL_NS}}}part")] for m in root.findall(f"{{{WSDL_NS}}}message")}
        self.ops: dict[str, dict] = {}
        self.by_request: dict[str, str] = {}
        for pt in root.findall(f"{{{WSDL_NS}}}portType"):
            for op in pt.findall(f"{{{WSDL_NS}}}operation"):
                n = op.get("name")
                i = msgs[op.find(f"{{{WSDL_NS}}}input").get("message").split(":")[-1]]
                o = msgs[op.find(f"{{{WSDL_NS}}}output").get("message").split(":")[-1]]
                req = i[0].split(":")[-1] if i else None
                resp = o[0].split(":")[-1] if o else None
                self.ops[n] = {"request": req, "response": resp}
                if req:
                    self.by_request[req] = n
        # ID-type enumerations from appinfo
        self.id_enums: dict[str, set[str]] = {}
        simple = {s.get("name"): s for s in self.schema_el.iter(f"{{{XSD_NS}}}simpleType") if s.get("name")}
        for ct in self.schema_el.iter(f"{{{XSD_NS}}}complexType"):
            name = ct.get("name") or ""
            if name.endswith("ObjectIDType"):
                a = ct.find(f".//{{{XSD_NS}}}attribute")
                if a is not None and a.get("type"):
                    st = simple.get(a.get("type").split(":")[-1])
                    if st is not None:
                        self.id_enums[name] = {e.get("value") for e in st.iter(f"{{{WD}}}enumeration")}
        # element name -> declared type, for ID-type checks (element names are reused with the same type within the schema)
        self.complex = {c.get("name"): c for c in self.schema_el.findall(f"{{{XSD_NS}}}complexType")}

    @property
    def schema(self) -> etree.XMLSchema:
        if self._schema is None:
            with _lock:
                if self._schema is None:
                    self._schema = etree.XMLSchema(copy.deepcopy(self.schema_el))
        return self._schema

    def validate(self, element: etree._Element) -> list[tuple[str, str]]:
        """Validate a global element; returns [(message, xpath)]."""
        doc = etree.fromstring(etree.tostring(element))
        if self.schema.validate(doc):
            return []
        out = []
        for err in self.schema.error_log:
            out.append((err.message, err.path or ""))
        return out

    def id_type_violations(self, element: etree._Element) -> list[str]:
        """Check every ID/@wd:type against the appinfo enumeration of its declared ObjectIDType."""
        issues = []
        for parent in element.iter(f"{{{WD}}}*"):
            ids = [c for c in parent if isinstance(c.tag, str) and c.tag == f"{{{WD}}}ID"]
            if not ids:
                continue
            otype = self._object_type_for(parent)
            allowed = self.id_enums.get(f"{otype[:-len('Type')]}IDType") if otype else None
            for i in ids:
                t = i.get(f"{{{WD}}}type")
                if allowed is not None and t not in allowed:
                    issues.append(f"{etree.QName(parent).localname}/ID type '{t}' not in {sorted(allowed)[:8]}")
        return issues

    @lru_cache(maxsize=4096)
    def _type_of_element_in(self, parent_type: str, child: str) -> str | None:
        ct = self.complex.get(parent_type)
        if ct is None:
            return None
        for e in ct.iter(f"{{{XSD_NS}}}element"):
            if e.get("name") == child and e.get("type"):
                return e.get("type").split(":")[-1]
        ext = ct.find(f".//{{{XSD_NS}}}extension")
        if ext is not None and ext.get("base"):
            return self._type_of_element_in(ext.get("base").split(":")[-1], child)
        return None

    def _object_type_for(self, el: etree._Element) -> str | None:
        chain = []
        cur = el
        while cur is not None and isinstance(cur.tag, str) and cur.tag.startswith(f"{{{WD}}}"):
            chain.append(etree.QName(cur).localname)
            cur = cur.getparent()
        chain.reverse()
        root_el = self.schema_el.find(f"{{{XSD_NS}}}element[@name='{chain[0]}']")
        if root_el is None:
            return None
        t = root_el.get("type").split(":")[-1]
        for name in chain[1:]:
            t = self._type_of_element_in(t, name)
            if t is None:
                return None
        return t


@lru_cache
def services() -> dict[str, Service]:
    d = Path(get_settings().wsdl_dir)
    return {n: Service(n, d / f"{n}.wsdl") for n in IMPLEMENTED}


def service(name: str) -> Service | None:
    return services().get(name)


def subset_wsdl(svc: Service, address: str) -> bytes:
    """WSDL limited to implemented operations; schema kept whole (superset of the type closure); soap:address rewritten."""
    doc = copy.deepcopy(svc.doc)
    root = doc.getroot()
    keep = set(IMPLEMENTED[svc.name])
    keep_msgs = set()
    for pt in root.findall(f"{{{WSDL_NS}}}portType"):
        for op in list(pt.findall(f"{{{WSDL_NS}}}operation")):
            if op.get("name") not in keep:
                pt.remove(op)
            else:
                for io in op:
                    if isinstance(io.tag, str) and io.get("message"):
                        keep_msgs.add(io.get("message").split(":")[-1])
    for b in root.findall(f"{{{WSDL_NS}}}binding"):
        for op in list(b.findall(f"{{{WSDL_NS}}}operation")):
            if op.get("name") not in keep:
                b.remove(op)
    for m in list(root.findall(f"{{{WSDL_NS}}}message")):
        if m.get("name") not in keep_msgs:
            root.remove(m)
    for a in root.iter(f"{{{SOAPBIND_NS}}}address"):
        a.set("location", address)
    return etree.tostring(doc, xml_declaration=True, encoding="UTF-8")
