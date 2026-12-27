"""Sends FoodPilot's account emails through Gmail SMTP (STARTTLS).

The address and App Password come from the environment and never leave the
server. Messages contain no text typed by a visitor, since anyone can ask for
a code to be sent to any address.
"""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from app.core.config import settings

logger = logging.getLogger(__name__)

PURPOSES = {
    "register": ("Your FoodPilot AI sign-up code", "Confirm your email", "create your account"),
    "login": ("Your FoodPilot AI sign-in code", "Sign in to FoodPilot AI", "sign in"),
    "reset": ("Your FoodPilot AI password reset code", "Reset your password", "reset your password"),
}


class EmailError(Exception):
    pass


def is_configured() -> bool:
    return bool(settings.gmail_address and settings.gmail_app_password)


def send_email(to: str, subject: str, text: str, html: str) -> None:
    if not is_configured():
        raise EmailError("email is not configured")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((settings.smtp_from_name, settings.gmail_address))
    message["To"] = to
    message.set_content(text)
    message.add_alternative(html, subtype="html")
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            # Google shows App Passwords in groups of four; the spaces are not part of it
            smtp.login(settings.gmail_address, settings.gmail_app_password.replace(" ", ""))
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        # the exception's text can quote addresses, so only its kind is logged
        logger.error("Email could not be sent: %s", type(exc).__name__)
        raise EmailError("email could not be sent") from None


def _page(title: str, body: str) -> str:
    return f"""<!doctype html>
<html><body style="margin:0;padding:24px;background:#f7f8fa;font-family:Segoe UI,Arial,sans-serif;color:#172033">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:440px;background:#ffffff;border-radius:18px;overflow:hidden;border:1px solid #e8ebf0">
<tr><td style="padding:20px 28px;background:#e8590c;color:#ffffff;font-size:20px;font-weight:800">FoodPilot AI</td></tr>
<tr><td style="padding:28px">
<h1 style="margin:0 0 14px;font-size:20px">{title}</h1>
{body}
</td></tr></table>
</td></tr></table></body></html>"""


def send_otp(to: str, code: str, purpose: str) -> None:
    subject, title, action = PURPOSES[purpose]
    minutes = settings.otp_expiry_seconds // 60
    text = (f"Your FoodPilot AI code to {action} is {code}.\n"
            f"It expires in {minutes} minutes and works once. Never share it.\n"
            "If you did not ask for it, you can ignore this email.")
    body = (f'<p style="margin:0 0 16px">Use this code to {action}:</p>'
            f'<p style="margin:0 0 16px;padding:16px;text-align:center;background:#fff3e8;border-radius:12px;'
            f'font-size:34px;font-weight:800;letter-spacing:10px">{code}</p>'
            f'<p style="margin:0;color:#7a8494;font-size:13px">It expires in {minutes} minutes and works once. '
            'Never share it. If you did not ask for it, you can ignore this email.</p>')
    send_email(to, subject, text, _page(title, body))


def send_account_exists(to: str) -> None:
    """Sent instead of a sign-up code, so the screen reveals nothing."""
    note = ("Someone asked to create a FoodPilot AI account with this address, but you already have one. "
            "Sign in, or use “Forgot password?” if you do not remember it.")
    send_email(to, "You already have a FoodPilot AI account", note,
               _page("You already have an account", f'<p style="margin:0">{note}</p>'))
