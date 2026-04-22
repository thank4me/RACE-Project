"""
Error Handler: API 에러 처리 모듈
"""

import logging
import smtplib
from email.mime.text import MIMEText

from core import config

logger = logging.getLogger(__name__)


def send_admin_email(subject: str, message: str) -> None:
    """시스템 관리자에게 긴급 알림 이메일 발송"""
    if not config.SMTP_USER or not config.ADMIN_EMAIL:
        logger.warning("SMTP 설정이 누락되어 이메일 알림을 보낼 수 없습니다.")
        return

    try:
        msg = MIMEText(message)
        msg["Subject"] = subject
        msg["From"] = config.SMTP_USER
        msg["To"] = config.ADMIN_EMAIL

        with smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT) as server:
            server.starttls()
            server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(msg)

        logger.info(f"관리자 알림 이메일 발송 성공: {subject}")
    except smtplib.SMTPConnectError as e:
        logger.error(f"SMTP 서버 연결 실패: {e}")
    except smtplib.SMTPAuthenticationError as e:
        logger.error(f"SMTP 인증 실패: {e}")
    except smtplib.SMTPException as e:
        logger.error(f"SMTP 오류: {e}")
    except Exception as e:
        logger.error(f"관리자 알림 이메일 발송 실패: {e}")
