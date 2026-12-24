"""SMTP email delivery using standard library smtplib (works with Gmail App Password or any SMTP)."""

from __future__ import annotations

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

from .formatter import build_html_body, build_plain_body, build_subject
from .models import AlertDecision, OfficialItem

logger = logging.getLogger(__name__)


def send_alert_email(item: OfficialItem, decision: AlertDecision, dry_run: bool = False) -> None:
    """Send a multipart (plain-text + HTML) alert email via SMTP."""
    subject = build_subject(item, decision)
    plain_body = build_plain_body(item, decision)
    html_body = build_html_body(item, decision)

    to_email = os.environ.get("ALERT_TO_EMAIL", "").strip()
    smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com").strip() or "smtp.gmail.com"
    smtp_port = int(os.environ.get("SMTP_PORT", "465").strip() or "465")
    smtp_user = os.environ.get("SMTP_USERNAME", "").strip()
    smtp_pass = os.environ.get("SMTP_PASSWORD", "").strip()
    from_email = os.environ.get("ALERT_FROM_EMAIL", smtp_user).strip() or smtp_user

    if dry_run:
        print("=" * 72)
        print(f"[DRY-RUN] RECIPIENT: {'configured' if to_email else '(ALERT_TO_EMAIL unset)'}")
        print(f"[DRY-RUN] SUBJECT: {subject}")
        print("-" * 72)
        print(plain_body)
        print("=" * 72)
        return

    if not to_email or not smtp_user or not smtp_pass:
        raise RuntimeError(
            "Missing SMTP configuration. Set ALERT_TO_EMAIL, SMTP_USERNAME, and SMTP_PASSWORD "
            "in GitHub Actions repository secrets."
        )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"SG Gov Urgent Alerts <{from_email}>"
    msg["To"] = to_email
    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")

    context = ssl.create_default_context()
    if smtp_port == 465:
        with smtplib.SMTP_SSL(smtp_host, smtp_port, context=context, timeout=20) as server:
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
    else:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
            server.starttls(context=context)
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)

    logger.info("Sent email alert: %s", subject)
