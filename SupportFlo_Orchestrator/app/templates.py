"""The six offboarding email templates (from the two-workflow prompt). Placeholders use [Name] syntax.

Template 1 wording follows the approved design-safe decision C2: the record is re-evaluated, not discarded.
"""
from __future__ import annotations

import re

SIGN = {"hr_it": "HR & IT Offboarding Team", "asset": "IT Asset Management Team", "payroll": "Payroll & Finance Team",
        "hr": "Human Resources Team"}

TEMPLATES: dict[str, dict] = {
    "T1_NOTICE_PERIOD_INCOMPLETE": {
        "to": ["Employee_Email"], "cc": ["HR_Email", "Manager_Email"],
        "subject": "Action Required: Notice Period Not Completed - [Employee_Name] ([Employee_ID])",
        "body": ("Dear [Employee_Name],\n\nOur records in Workday indicate that your mandatory notice period has not yet been "
                 "completed (last working day: [Last_Working_Day]). Because the notice period requirement is currently unmet, "
                 "your offboarding request is on hold and will be re-evaluated automatically once the notice period ends.\n\n"
                 "Please connect with your Manager ([Manager_Name]) and HR ([HR_Email]) if your exit details need to change.\n\n"
                 "Best regards,\n" + SIGN["hr_it"]),
    },
    "T2_KT_INITIATION": {
        "to": ["Employee_Email", "New_Employee_Email"], "cc": ["HR_Email", "Manager_Email"],
        "subject": "Knowledge Transfer (KT) Initiation - [Employee_Name] | Ticket #[Ticket_Number]",
        "body": ("Dear [Employee_Name] and [New_Employee_Name],\n\nYour offboarding request has been logged under ServiceNow "
                 "Ticket #[Ticket_Number].\n\nPlease coordinate to complete the Knowledge Transfer (KT) of all ongoing "
                 "responsibilities, project documentation, and operational handovers to [New_Employee_Name] before "
                 "[Last_Working_Day]. Once completed, [Manager_Name] will review and approve the KT request in ServiceNow so we "
                 "can proceed with the remaining offboarding formalities.\n\nBest regards,\n" + SIGN["hr_it"]),
    },
    "T3_KT_NOT_APPROVED": {
        "to": ["Employee_Email", "New_Employee_Email"], "cc": ["Manager_Email", "HR_Email"],
        "subject": "Action Required: Knowledge Transfer (KT) Not Completed - [Employee_Name] | Ticket #[Ticket_Number]",
        "body": ("Dear [Employee_Name],\n\nOur records show that Knowledge Transfer (KT) to [New_Employee_Name] has not yet been "
                 "completed or approved by [Manager_Name] under ServiceNow Ticket #[Ticket_Number].\n\nPlease complete the KT "
                 "handover to [New_Employee_Name] and obtain [Manager_Name]'s approval in ServiceNow so that we can proceed "
                 "further with your exit clearance.\n\nBest regards,\n" + SIGN["hr_it"]),
    },
    "T4_DEVICE_HANDOVER_PENDING": {
        "to": ["Personal_Email"], "cc": ["Manager_Email", "HR_Email"],
        "subject": "Action Required: Company Device Handover Pending - [Employee_Name] ([Employee_ID]) | Ticket #[Ticket_Number]",
        "body": ("Dear [Employee_Name],\n\nOur IT Asset Management records indicate that your assigned company device(s) have not "
                 "yet been handed over (Reference Ticket: #[Ticket_Number]).\n\nPending items: [Pending_Devices]\n\nPlease return "
                 "all company-issued hardware (laptop, charger, ID badge, and accessories) to the IT Asset Desk immediately so we "
                 "can complete your IT clearance and proceed with your final settlement.\n\nBest regards,\n" + SIGN["asset"]),
    },
    "T5_FINAL_PAYMENT_COMPLETED": {
        "to": ["Personal_Email"], "cc": ["HR_Email"],
        "subject": "Final Settlement Payment Completed Successfully - [Employee_Name] ([Employee_ID])",
        "body": ("Dear [Employee_Name],\n\nWe are pleased to confirm that your final settlement payment of [Pending_Amount] has been "
                 "completed successfully (Transaction Reference: [Payment_Transaction_ID]).\n\nThe settled amount will reflect in "
                 "your registered bank account within 1-2 business days. Your detailed Full & Final (FnF) settlement payslip will "
                 "be shared alongside your exit documents.\n\nBest regards,\n" + SIGN["payroll"]
                 + "\n\n(Demo: simulated payment, no money moves.)"),
    },
    "T6_OFFBOARDING_COMPLETED": {
        "to": ["Personal_Email"], "cc": ["HR_Email", "Manager_Email"],
        "subject": "Offboarding Process Completed Successfully - Thank You, [Employee_Name]!",
        "body": ("Dear [Employee_Name],\n\nWe are pleased to inform you that you have completed all stages of your offboarding "
                 "process successfully (Reference Ticket: #[Ticket_Number]). Your Knowledge Transfer, IT device handover, access "
                 "revocation (Entra ID, M365, Purview, and Active Directory), and final settlement clearance are now complete.\n\n"
                 "What Happens Next:\n- Official Exit Letters: Your Relieving Letter, Experience Certificate, and Full & Final "
                 "Settlement Statement will be sent to this email address within 2 working days.\n- Tax & Statutory Documents: "
                 "Your annual tax statement / Form 16 will be shared during the standard financial year-end cycle.\n- Post-Exit "
                 "Support: For any future employment verification or HR assistance, please contact us at [HR_Email].\n\nThank you "
                 "for your valuable contributions, commitment, and hard work during your tenure with us. We wish you every success "
                 "in your future endeavors!\n\nWarm regards,\n" + SIGN["hr"]),
    },
}

_PH = re.compile(r"\[([A-Za-z_]+)\]")


def fill(text: str, values: dict) -> str:
    return _PH.sub(lambda m: str(values.get(m.group(1), m.group(0))), text)


def render(template_id: str, values: dict) -> dict:
    t = TEMPLATES[template_id]
    addr = lambda keys: [values[k] for k in keys if values.get(k)]  # noqa: E731
    return {"template": template_id, "to": addr(t["to"]), "cc": addr(t["cc"]),
            "subject": fill(t["subject"], values), "body": fill(t["body"], values)}
