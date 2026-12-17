"""Built-in mail catcher (SMTP on P_SMTP_Port, default 2525) and the sender used by the Python test executor.

Nothing leaves this machine: the catcher accepts every message and stores it for the Control Centre Inbox.
Mail with the X-SupportFlo-Case / X-SupportFlo-Template headers (Python executor) is linked directly; AE mail, which cannot\nset custom headers, is linked by the ticket number or employee id in the subject and the template by its subject line.
"""
from __future__ import annotations

import logging
import re
import smtplib
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default as default_policy
from email.utils import getaddresses

from app.config import get_settings

log = logging.getLogger("orchestrator.mail")


class CatcherHandler:
    def __init__(self, store):
        self.store = store

    async def handle_DATA(self, server, session, envelope):  # aiosmtpd hook
        try:
            msg = BytesParser(policy=default_policy).parsebytes(envelope.original_content or envelope.content)
            body_part = msg.get_body(preferencelist=("plain", "html"))
            body = body_part.get_content() if body_part else ""
            to = [a for _, a in getaddresses(msg.get_all("To", []))]
            cc = [a for _, a in getaddresses(msg.get_all("Cc", []))]
            subject = str(msg.get("Subject", ""))
            case_id = msg.get("X-SupportFlo-Case") or link_case(self.store, subject, body)
            template = msg.get("X-SupportFlo-Template") or infer_template(subject)
            self.store.add_email(case_id, template, envelope.mail_from, to or list(envelope.rcpt_tos), cc, subject, body,
                                 len(envelope.content))
        except Exception as e:  # never reject: a demo mail must not fail the workflow
            log.warning("mail catcher could not parse a message: %s", e)
        return "250 Message accepted for delivery"


_TICKET = re.compile(r"\b(RITM|REQ|INC)\d{5,}\b")
_EMPLOYEE = re.compile(r"\bEMP-\d+\b")
# subject prefixes of T1-T6 (app/templates.py); AE's Mail step cannot add the X-SupportFlo-* headers
_SUBJECTS = [("Notice Period Not Completed", "T1_NOTICE_PERIOD_INCOMPLETE"), ("Knowledge Transfer (KT) Initiation", "T2_KT_INITIATION"),
             ("Knowledge Transfer (KT) Not Completed", "T3_KT_NOT_APPROVED"), ("Company Device Handover Pending", "T4_DEVICE_HANDOVER_PENDING"),
             ("Final Settlement Payment Completed", "T5_FINAL_PAYMENT_COMPLETED"), ("Offboarding Process Completed", "T6_OFFBOARDING_COMPLETED")]


def infer_template(subject: str) -> str | None:
    for key, tid in _SUBJECTS:
        if key.lower() in subject.lower():
            return tid
    return None


def link_case(store, subject: str, body: str) -> str | None:
    """Mail without the X-SupportFlo-Case header (AE sends): match the ticket number, then the employee id, newest open case."""
    cases = store.cases()
    for text in (subject, body):
        m = _TICKET.search(text or "")
        if m:
            hit = [c for c in cases if c.get("ticket_number") == m.group(0)]
            if hit:
                return hit[0]["case_id"]
    for text in (subject, body):
        m = _EMPLOYEE.search(text or "")
        if m:
            hit = [c for c in cases if c.get("employee_id") == m.group(0)]
            open_ = [c for c in hit if c.get("status") not in ("CLOSED", "CANCELLED")]
            if open_ or hit:
                return (open_ or hit)[0]["case_id"]
    return None


def start_catcher(store):
    s = get_settings()
    if not s.smtp_enabled:
        return None
    from aiosmtpd.controller import Controller
    ctl = Controller(CatcherHandler(store), hostname=s.smtp_host, port=s.smtp_port)
    ctl.start()
    log.info("mail catcher listening on %s:%s", s.smtp_host, s.smtp_port)
    return ctl


def send(store, case_id: str, mail: dict) -> dict:
    """Send through the catcher over SMTP (same path as AE). If SMTP is off (tests), store directly."""
    s = get_settings()
    if not s.smtp_enabled:
        return store.add_email(case_id, mail["template"], s.sender_email, mail["to"], mail["cc"], mail["subject"], mail["body"],
                               len(mail["body"]))
    m = EmailMessage()
    m["From"] = s.sender_email
    m["To"] = ", ".join(mail["to"])
    if mail["cc"]:
        m["Cc"] = ", ".join(mail["cc"])
    m["Subject"] = mail["subject"]
    m["X-SupportFlo-Case"] = case_id
    m["X-SupportFlo-Template"] = mail["template"]
    m.set_content(mail["body"])
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
        smtp.send_message(m)
    return {"sent": True}
