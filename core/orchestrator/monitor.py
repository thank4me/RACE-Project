"""
Monitor: 모니터링 및 로깅 모듈
"""

import logging
import os
import smtplib
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from logging.handlers import RotatingFileHandler

from core import config

logger = logging.getLogger(__name__)


class Monitor:
    """모니터링 및 로깅"""

    def __init__(self: "Monitor"):  # self 타입 힌트 추가
        os.makedirs("logs", exist_ok=True)
        logger.setLevel(config.LOG_LEVEL)
        if not logger.handlers:
            file_handler = RotatingFileHandler(
                os.path.join("logs", "orchestrator.log"),
                maxBytes=10 * 1024 * 1024,
                backupCount=5,
                encoding="utf-8",
            )
            file_handler.setFormatter(logging.Formatter(config.LOG_FORMAT))
            logger.addHandler(file_handler)

    def get_recent_logs(self, line_count: int = 100) -> str:
        """최근 로그 내용을 읽어옵니다."""
        log_path = os.path.join("logs", "orchestrator.log")
        if not os.path.exists(log_path):
            return "Log file not found."

        try:
            with open(log_path, encoding="utf-8") as f:
                lines = f.readlines()
                return "".join(lines[-line_count:])
        except (FileNotFoundError, OSError) as e:
            logger.error(f"로그 파일 읽기 오류 ({log_path}): {e}")
            return f"Error reading log file: {e}"
        except Exception as e:
            logger.error(f"로그 파일 읽기 중 알 수 없는 오류 발생 ({log_path}): {e}")
            return f"An unexpected error occurred while reading the log file: {e}"

    def send_email_report(
        self, subject: str, report_content: str, filename: str
    ) -> None:
        """분석 리포트를 이메일 첨부파일로 전송합니다."""
        if not config.SMTP_USER or not config.ADMIN_EMAIL:
            logger.warning("SMTP 설정 누락으로 이메일 리포트를 전송할 수 없습니다.")
            return

        try:
            msg = MIMEMultipart()
            msg["Subject"] = subject
            msg["From"] = config.SMTP_USER
            msg["To"] = config.ADMIN_EMAIL

            email_body = (
                f"KRA AI 분석 리포트가 생성되었습니다.\n"
                f"파일명: {filename}\n\n"
                f"자세한 내용은 첨부파일을 확인해 주세요."
            )
            msg.attach(MIMEText(email_body, "plain"))

            attachment = MIMEApplication(report_content.encode("utf-8"))
            attachment.add_header(
                "Content-Disposition", "attachment", filename=filename
            )
            msg.attach(attachment)

            recent_logs = self.get_recent_logs()
            log_attachment = MIMEApplication(recent_logs.encode("utf-8"))
            log_attachment.add_header(
                "Content-Disposition", "attachment", filename="orchestrator_recent.log"
            )
            msg.attach(log_attachment)

            with smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT) as server:
                server.starttls()
                server.login(config.SMTP_USER, config.SMTP_PASSWORD)
                server.send_message(msg)

            logger.info(f"이메일 리포트(첨부파일) 전송 성공: {subject}")

        # SMTP 관련 예외 및 네트워크 오류에 대한 구체적인 처리
        except smtplib.SMTPConnectError as e:
            logger.error(
                f"SMTP 서버 연결 실패 ({config.SMTP_SERVER}:{config.SMTP_PORT}): {e}"
            )
        except smtplib.SMTPAuthenticationError as e:
            logger.error(f"SMTP 인증 실패 (사용자: {config.SMTP_USER}): {e}")
        except smtplib.SMTPException as e:
            logger.error(f"SMTP 오류 발생: {e}")
        except ConnectionRefusedError as e:
            logger.error(
                f"네트워크 연결 거부 ({config.SMTP_SERVER}:{config.SMTP_PORT}): {e}"
            )
        except TimeoutError as e:
            logger.error(f"SMTP 통신 시간 초과: {e}")
        except Exception as e:  # 예상치 못한 다른 오류 처리
            logger.error(f"이메일 리포트 전송 중 알 수 없는 오류 발생: {e}")
