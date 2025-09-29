import os
import asyncio
import logging
import smtplib
from email.message import EmailMessage
from typing import Iterable, Optional

logger = logging.getLogger(__name__)


class EmailService:
    """Lightweight SMTP wrapper for sending transactional emails asynchronously."""

    def __init__(self) -> None:
        self.host: Optional[str] = os.getenv("SMTP_HOST")
        self.port: int = int(os.getenv("SMTP_PORT", 587))
        self.username: Optional[str] = os.getenv("SMTP_USERNAME")
        self.password: Optional[str] = os.getenv("SMTP_PASSWORD")
        self.use_tls: bool = os.getenv("SMTP_USE_TLS", "true").lower() in {"1", "true", "yes"}
        self.use_ssl: bool = os.getenv("SMTP_USE_SSL", "false").lower() in {"1", "true", "yes"}
        self.timeout: int = int(os.getenv("SMTP_TIMEOUT", 30))
        self.default_sender: Optional[str] = os.getenv("EMAIL_FROM_ADDRESS")

        if self.use_ssl and self.use_tls:
            logger.warning("Both SMTP_USE_SSL and SMTP_USE_TLS are enabled. Defaulting to TLS only.")
            self.use_ssl = False

        self.enabled: bool = bool(self.host and self.default_sender)
        if not self.enabled:
            logger.warning("Email service disabled: SMTP_HOST or EMAIL_FROM_ADDRESS not configured.")

    async def send_email(
        self,
        *,
        subject: str,
        recipients: Iterable[str],
        body_text: str,
        body_html: Optional[str] = None,
        sender: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> None:
        """Send an email, deferring blocking SMTP I/O to a background thread."""
        if not self.enabled:
            raise RuntimeError("Email service is not configured. Unable to send email.")

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = sender or self.default_sender
        message["To"] = ", ".join(recipients)
        if reply_to:
            message["Reply-To"] = reply_to

        message.set_content(body_text)
        if body_html:
            message.add_alternative(body_html, subtype="html")

        await asyncio.to_thread(self._send_message, message)

    def _send_message(self, message: EmailMessage) -> None:
        try:
            if self.use_ssl:
                with smtplib.SMTP_SSL(self.host, self.port, timeout=self.timeout) as smtp:
                    self._authenticate_and_send(smtp, message)
            else:
                with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as smtp:
                    if self.use_tls:
                        smtp.starttls()
                    self._authenticate_and_send(smtp, message)
        except Exception as exc:
            logger.exception("Failed to send email via SMTP: %s", exc)
            raise

    def _authenticate_and_send(self, smtp: smtplib.SMTP, message: EmailMessage) -> None:
        if self.username and self.password:
            smtp.login(self.username, self.password)
        smtp.send_message(message)


email_service = EmailService()
