import smtplib
import logging
from email.message import EmailMessage

from app.config.settings import get_settings

logger = logging.getLogger(__name__)


def deliver_email(recipient: str, subject: str, body: str) -> bool:
    settings = get_settings()
    if not settings.email_configured:
        logger.warning("Email delivery is unavailable because SMTP is not configured.")
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
        if settings.smtp_use_starttls:
            server.starttls()
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(message)
    return True
