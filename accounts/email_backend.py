"""Transactional email adapter; sends plain text via a fixed HTTPS endpoint.

A provider credential must have sending-only access to the verified domain.
No email body, reset link, recipient or provider credential is logged here.
"""
import json
from email.utils import parseaddr
from urllib.error import URLError, HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

from .legal import SUPPORT_EMAIL

API_URL = "https://api.resend.com/emails"
SENDER_ADDRESS = "notificaciones@cuentas.ignicionhvacr.com"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def configured():
    return bool(settings.IGNICION_RESEND_DOMAIN_VERIFIED
        and settings.IGNICION_RESEND_API_KEY.strip()
        and parseaddr(settings.DEFAULT_FROM_EMAIL)[1].lower() == SENDER_ADDRESS)


class ResendEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        sent = 0
        for email in email_messages:
            if not configured() or len(email.to) != 1 or email.cc or email.bcc or email.attachments:
                if self.fail_silently:
                    continue
                raise RuntimeError("El envío de correo de recuperación no está configurado.")
            if parseaddr(email.from_email)[1].lower() != SENDER_ADDRESS:
                if self.fail_silently:
                    continue
                raise RuntimeError("Remitente no autorizado.")
            payload = {"from":email.from_email, "to":email.to,
                       "subject":email.subject, "text":email.body, "reply_to":[SUPPORT_EMAIL]}
            req = Request(API_URL, method="POST", data=json.dumps(payload).encode("utf-8"),
                headers={"Authorization":"Bearer "+settings.IGNICION_RESEND_API_KEY.strip(),
                         "Content-Type":"application/json","User-Agent":"IgnicionHVACR/1.0"})
            try:
                with build_opener(NoRedirect()).open(req, timeout=8) as response:
                    result = json.loads(response.read(65536))
                if not isinstance(result, dict) or not isinstance(result.get("id"), str) or not result["id"]:
                    raise ValueError("invalid provider confirmation")
            except (URLError, HTTPError, OSError, ValueError):
                if self.fail_silently:
                    continue
                raise RuntimeError("El proveedor no confirmó el envío de correo.") from None
            sent += 1
        return sent
