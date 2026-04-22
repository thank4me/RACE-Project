"""
KRAOrchestrator: Autonomous Orchestrator (v9.3.7)
- RI 기반 자산 분배기 (5-SLOT 투자 포트폴리오)
- 분석 전/후 결과를 Prelim / Final 포맷의 Markdown 리포트로 덤프
"""

import logging
import os
import sys
from typing import Any, Dict, Optional

import core.bootstrap as bootstrap
from core import config
from core.api_client import KRA_API_Client
from core.db_helper import KRA_DB_Helper
from core.orchestrator.pipeline import (
    build_horse_data,
    get_recommendation,
    print_progress,
    process_race,
    run_pipeline,
)
from core.orchestrator.reporting import (
    generate_race_detail_md,
    get_recent_logs,
    send_email_report,
    write_integrated_report,
)

bootstrap.initialize()

# 로깅 설정: logs/orchestrator.log 파일에 기록
os.makedirs("logs", exist_ok=True)
logger = logging.getLogger(__name__)
logger.setLevel(config.LOG_LEVEL)
if not logger.handlers:
    # 10MB 크기 제한, 최대 5개의 백업 파일 유지
    from logging.handlers import RotatingFileHandler

    file_handler = RotatingFileHandler(
        os.path.join("logs", "orchestrator.log"),
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter(config.LOG_FORMAT))
    logger.addHandler(file_handler)


class KRAOrchestrator:
    """
    [Phase 4] KRA QUAD: Autonomous Orchestrator (v9.3.7)
    - RI 기반 자산 분배기 (5-SLOT 투자 포트폴리오)
    - 분석 전/후 결과를 Prelim / Final 포맷의 Markdown 리포트로 덤프
    """

    def __init__(self) -> None:
        service_key = os.environ.get("KRA_SERVICE_KEY", "dummy_key")
        self.api_client = KRA_API_Client(service_key)
        self.db = KRA_DB_Helper()

        # Reports 디렉토리 셋업
        os.makedirs("reports", exist_ok=True)

        # 전략 설정 (기본값: balanced)
        self.strategy = "balanced"

        logger.info("KRAOrchestrator initialized successfully")

    def allocate_funds(self, total_budget: float = 100000.0) -> Dict[str, float]:
        """
        [v9.3.7] RI 기반 자산 분배 알고리즘
        5개의 SLOT에 자금을 자동 할당
        """
        try:
            # 기본 할당 로직
            allocation = {
                "slot_1": total_budget * 0.25,  # 안전 슬롯
                "slot_2": total_budget * 0.20,  # 성장 슬롯
                "slot_3": total_budget * 0.15,  # 공격 슬롯
                "slot_4": total_budget * 0.15,  # 기회 슬롯
                "slot_5": total_budget * 0.25,  # 유동성 슬롯
            }

            logger.info(f"Funds allocated: {allocation}")
            return allocation

        except Exception as e:
            logger.error(f"Failed to allocate funds: {e}")
            return {"error": str(e)}

    # 보고 메서드 (분리된 모듈 사용)
    def get_recent_logs(self, line_count: int = 100) -> str:
        """최근 로그 가져오기"""
        return get_recent_logs(line_count)

    def send_email_report(
        self, subject: str, report_content: str
    ) -> bool:
        """이메일 보고서 전송"""
        return send_email_report(
            subject,
            report_content,
            config.SMTP_SERVER,
            config.SMTP_PORT,
            config.SMTP_USER,
            config.SMTP_PASSWORD,
            config.ADMIN_EMAIL,
        )

    def write_integrated_report(
        self,
        report_data: Dict[str, Any],
        output_dir: str = "reports",
        filename: Optional[str] = None,
    ) -> str:
        """통합 보고서 작성"""
        return write_integrated_report(report_data, output_dir, filename)

    def generate_race_detail_md(self, race_data: Dict[str, Any]) -> str:
        """경주 상세 정보 마크다운 생성"""
        return generate_race_detail_md(race_data)

    # 파이프라인 메서드 (분리된 모듈 사용)
    def print_progress(
        self, current: int, total: int, prefix: str = "", suffix: str = ""
    ) -> None:
        """진행 상황 출력"""
        print_progress(current, total, prefix, suffix)

    def build_horse_data(
        self, hr_no: str, race_date: str, track_code: str, rc_no: int
    ) -> Dict[str, Any]:
        """마필 데이터 빌드"""
        return build_horse_data(self.db, hr_no, race_date, track_code, rc_no)

    def get_recommendation(
        self, features: Dict[str, Any], strategy: Optional[str] = None
    ) -> Dict[str, Any]:
        """추천 생성"""
        return get_recommendation(features, strategy or self.strategy)

    def process_race(
        self, race_date: str, track_code: str, rc_no: int, dry_run: bool = False
    ) -> Dict[str, Any]:
        """단일 경주 처리"""
        return process_race(self, race_date, track_code, rc_no, dry_run)

    def run_pipeline(
        self, target_date: str, track_filter: Optional[str] = None, dry_run: bool = False
    ) -> Dict[str, Any]:
        """전체 파이프라인 실행"""
        return run_pipeline(self, target_date, track_filter, dry_run)


# 테스트 및 진입점
if __name__ == "__main__":
    try:
        orchestrator = KRAOrchestrator()
        print("KRAOrchestrator initialized successfully")

        # 기본 기능 테스트
        logs = orchestrator.get_recent_logs(10)
        print(f"Recent logs (first 100 chars): {logs[:100]}...")

        # 파이프라인 테스트 (드라이런 모드)
        # result = orchestrator.run_pipeline("20260415", dry_run=True)
        # print(f"Pipeline result: {result['races_processed']} races processed")

    except Exception as e:
        logger.error(f"Orchestrator initialization failed: {e}")
        sys.exit(1)
