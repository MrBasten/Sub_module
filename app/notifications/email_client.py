import logging
import os

logger = logging.getLogger(__name__)

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.stub.local")
SMTP_PORT = int(os.getenv("SMTP_PORT", "25"))
SMTP_SENDER = os.getenv("SMTP_SENDER", "no-reply@example.com")

def send_email(to_email: str, subject: str, body: str) -> None:
    """
    SMTP stub: log instead of sending.
    """
    logger.info(
        "SMTP stub send to=%s subject=%s host=%s port=%s sender=%s body=%s",
        to_email,
        subject,
        SMTP_HOST,
        SMTP_PORT,
        SMTP_SENDER,
        body,
    )
