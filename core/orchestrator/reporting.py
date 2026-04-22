"""
Orchestrator Reporting Module
보고 및 로깅 관련 기능 분리
"""

import logging
import os
import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def get_recent_logs(log_dir: str = "logs", max_lines: int = 50) -> List[str]:
    """
    최근 로그 파일에서 로그 라인 가져오기

    Args:
        log_dir: 로그 디렉토리 경로
        max_lines: 가져올 최대 라인 수

    Returns:
        로그 라인 리스트
    """
    try:
        log_file = os.path.join(log_dir, "api_error.log")
        if not os.path.exists(log_file):
            return ["No log file found"]

        try:
            with open(log_file, encoding="utf-8") as f:
                lines = f.readlines()
                return lines[-max_lines:] if len(lines) > max_lines else lines
        except (FileNotFoundError, OSError) as e:
            logger.error(f"Failed to read logs: {e}")
            return [f"Error reading logs: {e}"]
    except Exception as e:
        logger.error(f"Unexpected error in get_recent_logs: {e}")
        return [f"Unexpected error: {e}"]


def send_email_report(
    subject: str,
    message: str,
    smtp_server: str,
    smtp_port: int,
    smtp_user: str,
    smtp_password: str,
    admin_email: str,
) -> bool:
    """
    이메일 보고서 전송

    Args:
        subject: 이메일 제목
        message: 이메일 내용
        smtp_server: SMTP 서버
        smtp_port: SMTP 포트
        smtp_user: SMTP 사용자
        smtp_password: SMTP 비밀번호
        admin_email: 관리자 이메일

    Returns:
        성공 여부
    """
    try:
        if not all([smtp_server, smtp_user, smtp_password, admin_email]):
            logger.warning("SMTP settings incomplete - cannot send email")
            return False

        msg = MIMEText(message)
        msg["Subject"] = subject
        msg["From"] = smtp_user
        msg["To"] = admin_email

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)

        logger.info(f"Email report sent: {subject}")
        return True

    except smtplib.SMTPException as e:
        logger.error(f"SMTP error sending email: {e}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error sending email: {e}")
        return False


def write_integrated_report(
    report_data: Dict[str, Any], output_dir: str = "reports", filename: str = None
) -> str:
    """
    통합 보고서 파일 작성

    Args:
        report_data: 보고서 데이터
        output_dir: 출력 디렉토리
        filename: 파일명 (None인 경우 자동 생성)

    Returns:
        생성된 파일 경로
    """
    try:
        os.makedirs(output_dir, exist_ok=True)

        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"integrated_report_{timestamp}.md"

        report_path = os.path.join(output_dir, filename)

        with open(report_path, "w", encoding="utf-8") as f:
            f.write("# KRA AI System Integrated Report\n\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

            # 기본 정보 섹션
            if "basic_info" in report_data:
                f.write("## Basic Information\n")
                for key, value in report_data["basic_info"].items():
                    f.write(f"- **{key}**: {value}\n")
                f.write("\n")

            # 경주 분석 섹션
            if "race_analysis" in report_data:
                f.write("## Race Analysis\n")
                for race_id, analysis in report_data["race_analysis"].items():
                    f.write(f"### Race {race_id}\n")
                    for key, value in analysis.items():
                        f.write(f"- **{key}**: {value}\n")
                    f.write("\n")

            # 추천 섹션
            if "recommendations" in report_data:
                f.write("## Recommendations\n")
                for i, rec in enumerate(report_data["recommendations"], 1):
                    f.write(f"### Recommendation {i}\n")
                    for key, value in rec.items():
                        f.write(f"- **{key}**: {value}\n")
                    f.write("\n")

            # 요약 통계
            if "summary_stats" in report_data:
                f.write("## Summary Statistics\n")
                for stat_name, stat_value in report_data["summary_stats"].items():
                    f.write(f"- **{stat_name}**: {stat_value}\n")
                f.write("\n")

        logger.info(f"Report written to {report_path}")
        return report_path

    except Exception as e:
        logger.error(f"Failed to write report: {e}")
        return ""


def generate_race_detail_md(race_data: Dict[str, Any]) -> str:
    """
    경주 상세 정보를 마크다운 형식으로 생성

    Args:
        race_data: 경주 데이터

    Returns:
        마크다운 형식 문자열
    """
    try:
        md_content = []
        md_content.append(f"# Race Analysis: {race_data.get('race_id', 'Unknown')}")
        md_content.append(f"Date: {race_data.get('race_date', 'N/A')}")
        md_content.append(f"Track: {race_data.get('track', 'N/A')}")
        md_content.append(f"Distance: {race_data.get('distance', 0)}m")
        md_content.append("")

        # 출전마 정보
        md_content.append("## Entrants Analysis")
        md_content.append("")
        md_content.append(
            "| Horse | Jockey | Trainer | Recent Form | Win Odds | Prediction |"
        )
        md_content.append(
            "|-------|--------|---------|-------------|----------|------------|"
        )

        for entrant in race_data.get("entrants", []):
            recent_form = ", ".join(
                map(str, entrant.get("recent_form", ["-", "-", "-"]))
            )
            md_content.append(
                f"| {entrant.get('horse_name', 'N/A')} | "
                f"{entrant.get('jockey', 'N/A')} | "
                f"{entrant.get('trainer', 'N/A')} | "
                f"{recent_form} | "
                f"{entrant.get('win_odds', 'N/A')} | "
                f"{entrant.get('prediction', 'N/A')} |"
            )

        md_content.append("")

        # 추천
        if "recommendation" in race_data:
            md_content.append("## Recommendation")
            md_content.append("")
            rec = race_data["recommendation"]
            md_content.append(f"- **Top Pick**: {rec.get('top_pick', 'None')}")
            md_content.append(f"- **Confidence**: {rec.get('confidence', 0):.2f}")
            md_content.append(f"- **Strategy**: {rec.get('strategy', 'None')}")
            md_content.append(f"- **Notes**: {rec.get('notes', 'None')}")

        return "\n".join(md_content)

    except Exception as e:
        logger.error(f"Failed to generate race detail MD: {e}")
        return f"# Error\n\nFailed to generate race details: {e}"
