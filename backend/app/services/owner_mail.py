"""Owner email delivery through the private outbox or opt-in development SMTP."""

import smtplib
import ssl
import uuid
from email.message import EmailMessage

from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.dependencies import Locale
from app.core.errors import ServiceUnavailableError
from app.models.owner_auth import OwnerTokenPurpose
from app.services.storage import get_private_storage

SUBJECTS = {
    "verify_email": {"en": "Verify your business owner email", "sq": "Verifikoni emailin e biznesit tuaj"},
    "reset_password": {"en": "Reset your business account password", "sq": "Rivendosni fjalëkalimin e llogarisë"},
}


def send_smtp(settings: Settings, message: EmailMessage) -> None:
    if not (settings.smtp_host and settings.smtp_user and settings.smtp_pass):
        raise ValueError("Incomplete owner SMTP settings.")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as client:
        client.starttls(context=ssl.create_default_context())
        client.login(settings.smtp_user, settings.smtp_pass.get_secret_value().strip())
        client.send_message(message)


async def deliver_owner_token(
    settings: Settings, email: str, locale: Locale, purpose: OwnerTokenPurpose, token: str
) -> None:
    if not settings.business_workflow_enabled:
        raise ServiceUnavailableError("Owner email delivery is disabled.", code="owner_delivery_unavailable")
    action = "verify-email" if purpose == "verify_email" else "reset-password"
    link = f"{settings.public_base_url}/{locale}/business/{action}#token={token}"
    message = EmailMessage()
    message["From"] = (
        settings.smtp_from or settings.smtp_user
        if settings.smtp_host
        else "StackNova development <no-reply@stacknova.invalid>"
    )
    message["To"] = email
    message["Subject"] = SUBJECTS[purpose][locale]
    message.set_content(f"{message['Subject']}\n\n{link}\n")
    try:
        if settings.smtp_host:
            await run_in_threadpool(send_smtp, settings, message)
            return
        storage = get_private_storage(settings)
        await run_in_threadpool(storage.save, f"owner-outbox/{uuid.uuid4()}.eml", message.as_bytes())
    except (OSError, ValueError):
        raise ServiceUnavailableError(
            "Owner email delivery is temporarily unavailable.", code="owner_delivery_unavailable"
        ) from None
