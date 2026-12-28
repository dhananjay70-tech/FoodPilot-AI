"""Sends FoodPilot's account emails from one Gmail account.

Over HTTPS with the Gmail API when its OAuth credentials are set (some hosts,
such as Render's free web services, block SMTP ports), otherwise over SMTP
(STARTTLS) with an App Password. SMTP is also tried if the API fails and an App
Password is set. Credentials come from the environment and never reach the
frontend. Messages contain no text typed by a visitor, since anyone can ask for
a code to be sent to any address.
"""

import base64
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

PURPOSES = {
    "register": ("Your FoodPilot AI sign-up code", "Confirm your email", "create your account"),
    "login": ("Your FoodPilot AI sign-in code", "Sign in to FoodPilot AI", "sign in"),
    "reset": ("Your FoodPilot AI password reset code", "Reset your password", "reset your password"),
}


class EmailError(Exception):
    pass


GMAIL_TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL_SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"


def _gmail_api_credentials() -> tuple[str, str, str]:
    # stripped: a value pasted into a host's dashboard can carry a stray newline
    return (settings.gmail_client_id.strip(), settings.gmail_client_secret.strip(),
            settings.gmail_refresh_token.strip())


def _uses_gmail_api() -> bool:
    return all(_gmail_api_credentials())


def is_configured() -> bool:
    return bool(settings.gmail_address and (settings.gmail_app_password or _uses_gmail_api()))


def _send_with_gmail_api(message: EmailMessage) -> None:
    client_id, client_secret, refresh_token = _gmail_api_credentials()
    try:
        with httpx.Client(timeout=settings.smtp_timeout_seconds) as client:
            token = client.post(GMAIL_TOKEN_URL, data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            })
            token.raise_for_status()
            client.post(
                GMAIL_SEND_URL,
                headers={"Authorization": f"Bearer {token.json()['access_token']}"},
                json={"raw": base64.urlsafe_b64encode(message.as_bytes()).decode()},
            ).raise_for_status()
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        # only Google's short error code is logged: its messages can quote addresses
        reason = type(exc).__name__
        if isinstance(exc, httpx.HTTPStatusError):
            try:
                error = exc.response.json().get("error")
            except ValueError:
                error = None
            if isinstance(error, dict):
                error = error.get("status")
            reason = f"Gmail API HTTP {exc.response.status_code} {error or ''}".strip()
        logger.error("Email could not be sent: %s", reason)
        raise EmailError("email could not be sent") from None


def send_email(to: str, subject: str, text: str, html: str) -> None:
    if not is_configured():
        raise EmailError("email is not configured")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((settings.smtp_from_name, settings.gmail_address))
    message["To"] = to
    message.set_content(text)
    message.add_alternative(html, subtype="html")
    if _uses_gmail_api():
        try:
            _send_with_gmail_api(message)
            return
        except EmailError:
            if not settings.gmail_app_password:
                raise
            logger.warning("Gmail API failed, trying SMTP")
    elif any(_gmail_api_credentials()):
        logger.warning("Gmail API is only partly configured: it needs the client id, "
                       "client secret and refresh token. Using SMTP.")
    _send_with_smtp(message)


def _send_with_smtp(message: EmailMessage) -> None:
    """Returns only once the server has accepted the message."""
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


def send_no_account(to: str) -> None:
    """Sent instead of a sign-in or reset code, so the screen reveals nothing."""
    note = ("Someone asked for a FoodPilot AI code for this address, but there is no active account for it. "
            "To open one, choose “Create Account”. If you did not ask, you can ignore this email.")
    send_email(to, "No FoodPilot AI account for this address", note,
               _page("No account found", f'<p style="margin:0">{note}</p>'))
