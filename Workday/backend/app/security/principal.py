"""Runtime principal (ISU via OAuth token or WS-Security) and permission registry (contract section 3)."""
from dataclasses import dataclass, field

from app.core.errors import DomainError
from app.models import IntegrationSystemUser, OAuthClient

# domain required per runtime operation (spec-named domains where evidenced; 'SIM:' synthetic otherwise)
OPERATION_DOMAINS: dict[str, tuple[str, ...]] = {
    "staffing.workers": ("Worker Data: Public Worker Reports",),
    "staffing.jobs": ("Worker Position: View",),
    "common.workers": ("Worker Data: Public Worker Reports",),
    "common.directReports": ("Reports: Manager",),
    "common.supervisoryOrganizations": ("Reports: Organization",),
    "bp.read": ("Public Business Processes",),
    "bp.write": ("Public Business Processes",),
    "wql": ("Workday Query Language",),
    "soap.Get_Workers": ("Worker Data: Public Worker Reports", "Worker Data: Workers"),
    "soap.Get_Workday_Account": ("SIM: Workday Accounts",),
    "soap.Update_Workday_Account": ("SIM: Workday Accounts",),
    "soap.Terminate_Employee": ("SIM: Staffing Termination",),
    "soap.Import_Terminate_Employee": ("SIM: Staffing Termination",),
    "soap.End_Contingent_Worker_Contract": ("SIM: Staffing Termination",),
    "soap.Get_Event_Detail": ("Public Business Processes",),
    "soap.Cancel_Business_Process": ("Public Business Processes",),
    "soap.Rescind_Business_Process": ("Public Business Processes",),
    "soap.Reassign_Business_Process_Step": ("Public Business Processes",),
    "soap.Approve_Business_Process": ("Public Business Processes",),
    "soap.Deny_Business_Process": ("Public Business Processes",),
    "soap.Send_Back_Business_Process": ("Public Business Processes",),
    "soap.Get_Import_Processes": ("SIM: Import Processes",),
    "soap.Get_Import_Process_Messages": ("SIM: Import Processes",),
    "canonical.roles": ("SIM: Organization Roles",),
}
SOAP_PUT_OPS = {"Update_Workday_Account", "Terminate_Employee", "Import_Terminate_Employee", "End_Contingent_Worker_Contract",
                "Cancel_Business_Process", "Rescind_Business_Process", "Reassign_Business_Process_Step", "Approve_Business_Process",
                "Deny_Business_Process", "Send_Back_Business_Process"}


@dataclass
class RuntimePrincipal:
    isu: IntegrationSystemUser
    client: OAuthClient | None
    scopes: set[str]
    domains: dict[str, dict[str, bool]] = field(default_factory=dict)
    bp: set[tuple[str, str]] = field(default_factory=set)
    constrained_org_ids: list[int] | None = None
    _visible_cache: set | None = None

    @property
    def actor_type(self) -> str:
        return "OAUTH_CLIENT" if self.client else "ISU"

    @property
    def actor_ref(self) -> str:
        return f"{self.client.client_id}:{self.isu.user_name}" if self.client else self.isu.user_name

    def has_domain(self, op: str, mode: str) -> bool:
        """mode: rest_view | rest_modify | soap_get | soap_put"""
        need = OPERATION_DOMAINS.get(op)
        if not need:
            return False
        return all(self.domains.get(d, {}).get(mode, False) for d in need)

    def has_bp(self, bp_type: str, action: str) -> bool:
        return (bp_type, action) in self.bp


def build(isu: IntegrationSystemUser, client: OAuthClient | None, scopes: set[str]) -> RuntimePrincipal:
    p = RuntimePrincipal(isu=isu, client=client, scopes=scopes)
    constrained: set[int] = set()
    unconstrained = False
    for g in isu.groups:
        for dp in g.domain_permissions:
            cur = p.domains.setdefault(dp.domain_name, {"rest_view": False, "rest_modify": False, "soap_get": False, "soap_put": False})
            for k in cur:
                cur[k] = cur[k] or getattr(dp, k)
        for bpp in g.bp_permissions:
            p.bp.add((bpp.bp_type, bpp.action))
        if g.group_type == "ISSG_CONSTRAINED":
            constrained.update(g.constrained_org_ids or [])
        else:
            unconstrained = True
    p.constrained_org_ids = None if unconstrained or not isu.groups else sorted(constrained)
    return p


def require_domain(p: RuntimePrincipal, op: str, mode: str) -> None:
    if not p.has_domain(op, mode):
        raise DomainError("SIM-DOMAIN-DENIED", "The caller's security groups do not grant access to this operation's domain.", 403,
                          kind="permission")


def require_bp(p: RuntimePrincipal, bp_type: str, action: str) -> None:
    if not p.has_bp(bp_type, action):
        code = "A2443" if action == "RESCIND" else "SIM-BP-POLICY-DENIED"
        raise DomainError(code, f"The caller is not permitted to {action.lower()} {bp_type.replace('_', ' ').title()} business processes.",
                          403, kind="permission", result_code="PERMISSION_DENIED")


def require_scope(p: RuntimePrincipal, scope: str) -> None:
    if scope not in p.scopes:
        raise DomainError("SIM-SCOPE-MISSING", f"Token scope '{scope}' is required.", 403, kind="permission", result_code="PERMISSION_DENIED")
