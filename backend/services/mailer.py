"""Send plain-text email: Brevo HTTPS API, else SMTP, else print to the console.

Render's free plan blocks SMTP ports, so production uses the Brevo API (port 443).
"""
import json
import smtplib
import ssl
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import parseaddr

from backend import config

BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def _send_brevo(to, subject, body):
    name, address = parseaddr(config.MAIL_FROM)
    if not address or address.endswith("@localhost"):
        print("[mail error] MAIL_FROM must be a sender address verified in Brevo", flush=True)
        return False
    payload = {
        "sender": {"name": name or "HireFit", "email": address},
        "to": [{"email": to}],
        "subject": subject,
        "textContent": body,
    }
    request = urllib.request.Request(
        BREVO_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"api-key": config.BREVO_API_KEY, "content-type": "application/json", "accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return 200 <= response.status < 300
    except urllib.error.HTTPError as error:
        print(f"[mail error] Brevo answered {error.code}: {error.read()[:300]!r}", flush=True)
    except Exception as error:  # never break the request because mail failed
        print("[mail error]", error, flush=True)
    return False


def _send_smtp(to, subject, body):
    message = EmailMessage()
    message["From"] = config.MAIL_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    context = ssl.create_default_context()
    try:
        if config.SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, context=context, timeout=15)
        else:
            server = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15)
            server.starttls(context=context)
        with server:
            if config.SMTP_USER:
                server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(message)
        return True
    except Exception as error:  # never break the request because mail failed
        print("[mail error]", error, flush=True)
        return False


def send_email(to, subject, body):
    """Returns True when the message was handed to a mail provider."""
    if config.BREVO_API_KEY:
        return _send_brevo(to, subject, body)
    if config.SMTP_HOST:
        return _send_smtp(to, subject, body)
    print(f"\n[mail not configured, printing instead]\nTo: {to}\nSubject: {subject}\n\n{body}\n", flush=True)
    return False
