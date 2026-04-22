"""
Notification Service Module
Email and alert notifications for the KRA AI System
"""

import logging
import smtplib
from email.mime.text import MIMEText

from core import config

logger = logging.getLogger(__name__)


class NotificationService:
    """Centralized notification service for system alerts and emails."""

    @staticmethod
    def send_admin_email(subject: str, message: str) -> bool:
        """Send administrative email notification.

        Args:
            subject: Email subject
            message: Email body content

        Returns:
            True if successful, False otherwise
        """
        if not config.SMTP_USER or not config.ADMIN_EMAIL:
            logger.warning("SMTP settings missing - cannot send email notification")
            return False

        try:
            msg = MIMEText(message)
            msg["Subject"] = subject
            msg["From"] = config.SMTP_USER
            msg["To"] = config.ADMIN_EMAIL

            with smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT) as server:
                server.starttls()
                server.login(config.SMTP_USER, config.SMTP_PASSWORD)
                server.send_message(msg)

            logger.info(f"Admin notification email sent: {subject}")
            return True

        except smtplib.SMTPException as e:
            logger.error(f"SMTP error sending admin email: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending admin email: {e}")
            return False

    @staticmethod
    def send_size_exceeded_alert(api_id: str, content_length: str) -> bool:
        """Send specific alert for size limit exceeded."""
        subject = f"[KRA] Size Exceeded Alert - {api_id}"
        message = f"API: {api_id}\nContent-Length: {content_length}"
        return NotificationService.send_admin_email(subject, message)

    @staticmethod
    def send_download_limit_alert(api_id: str) -> bool:
        """Send specific alert for download limit reached."""
        subject = f"[KRA] Download Limit Alert - {api_id}"
        message = f"API: {api_id} has reached download limit"
        return NotificationService.send_admin_email(subject, message)
