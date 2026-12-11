"""Email from the hotel's own mailbox (receipts, payment links). Any provider with SMTP works: the hotel's domain,
Gmail (with an app password), Outlook, Sapo, Hostinger. Sending runs in the background so the kiosk never waits
for the mail server; the result is written to the audit log."""
import smtplib
import ssl
import threading
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

import core


class MailError(Exception):
    pass


def configured(s):
    return bool(s.get("smtp_host") and s.get("smtp_from"))


def send(s, to, subject, text, html=None):
    if not configured(s):
        raise MailError("email_not_configured")
    to = (to or "").strip()
    if "@" not in to or len(to) > 200 or "\n" in to:
        raise MailError("email_wrong")
    msg = EmailMessage()
    msg["Subject"] = subject[:200]
    msg["From"] = formataddr((s.get("hotel_name") or "", s["smtp_from"]))
    msg["To"] = to
    msg["Message-ID"] = make_msgid(domain=s["smtp_from"].split("@")[-1] or None)
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    host, port = s["smtp_host"], int(s.get("smtp_port") or 587)
    sec = s.get("smtp_security") or "starttls"
    ctx = ssl.create_default_context()
    try:
        if sec == "ssl":
            server = smtplib.SMTP_SSL(host, port, timeout=20, context=ctx)
        else:
            server = smtplib.SMTP(host, port, timeout=20)
            server.ehlo()
            if sec == "starttls":
                server.starttls(context=ctx)
                server.ehlo()
        with server:
            if s.get("smtp_user"):
                server.login(s["smtp_user"], s.get("smtp_password") or "")
            server.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        raise MailError("email_login_failed")
    except (smtplib.SMTPException, OSError) as e:
        raise MailError("email_failed: " + str(e)[:120])


def send_later(s, to, subject, text, html=None, stay_id=None, what="email"):
    """Sends in a background thread and records the outcome on the stay."""
    def go():
        try:
            send(s, to, subject, text, html)
            res = "sent"
        except MailError as e:
            res = str(e)
        try:
            with core.db(True) as con:
                core.audit(con, "system", f"{what}_{'sent' if res == 'sent' else 'failed'}", "stay", stay_id, f"{to}: {res}")
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()
