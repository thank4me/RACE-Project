"""
System Configuration Module
시스템 및 인프라 설정 관리
"""

import logging
import os
from typing import Any, Dict

logger = logging.getLogger(__name__)

# [1] 로깅 및 기본 시스템 설정
LOG_LEVEL = logging.INFO
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(message)s"

# 디버그 모드 (환경 변수 우선)
DEBUG_MODE = os.environ.get("DEBUG_MODE", "false").lower() == "true"

# 기본 데이터 디렉토리
BASE_DATA_DIR = "./data"
ARCHIVE_DIR = "./data/archive"

# 시스템 파라미터
TRACK_LINE_TOLERANCE = 5
PROGRESS_BAR_LEN = 20

# API 설정
KRA_SERVICE_KEY = ""
MAX_API_RESPONSE_SIZE = 5242880  # 5MB
HORSE_INFO_CACHE_TTL_DAYS = 90  # 90 days
JOCKEY_TRAINER_STATS_CACHE_TTL_DAYS = 7  # 7 days

# [6] SMTP 및 알림 설정 (환경 변수 우선)
SMTP_SERVER = os.environ.get("SMTP_SERVER", "localhost")
SMTP_PORT = int(os.environ.get("SMTP_PORT", 587))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "")


def load_system_configs(global_settings: Dict[str, Any]) -> None:
    """
    전역 설정에서 시스템 관련 설정 로드

    Args:
        global_settings: 전역 설정 딕셔너리
    """
    try:
        # 로깅 설정
        global LOG_LEVEL, LOG_FORMAT
        system_settings = global_settings.get("system", {})

        log_level_str = system_settings.get("log_level", "INFO")
        LOG_LEVEL = getattr(logging, log_level_str, logging.INFO)
        LOG_FORMAT = system_settings.get("log_format", LOG_FORMAT)

        # 디렉토리 설정
        global BASE_DATA_DIR, ARCHIVE_DIR
        BASE_DATA_DIR = system_settings.get("base_data_dir", BASE_DATA_DIR)
        ARCHIVE_DIR = system_settings.get("archive_dir", ARCHIVE_DIR)

        # 시스템 파라미터
        global TRACK_LINE_TOLERANCE, PROGRESS_BAR_LEN
        strategy_defaults = global_settings.get("strategy_defaults", {})
        TRACK_LINE_TOLERANCE = system_settings.get(
            "track_line_tolerance", TRACK_LINE_TOLERANCE
        )
        PROGRESS_BAR_LEN = strategy_defaults.get("progress_bar_len", PROGRESS_BAR_LEN)

        # API 설정
        global \
            KRA_SERVICE_KEY, \
            MAX_API_RESPONSE_SIZE, \
            HORSE_INFO_CACHE_TTL_DAYS, \
            JOCKEY_TRAINER_STATS_CACHE_TTL_DAYS
        api_settings = global_settings.get("api_settings", {})
        KRA_SERVICE_KEY = os.environ.get("KRA_SERVICE_KEY") or api_settings.get(
            "kra_service_key", KRA_SERVICE_KEY
        )
        MAX_API_RESPONSE_SIZE = api_settings.get(
            "max_response_size", MAX_API_RESPONSE_SIZE
        )
        HORSE_INFO_CACHE_TTL_DAYS = api_settings.get(
            "horse_info_cache_ttl_days", HORSE_INFO_CACHE_TTL_DAYS
        )
        JOCKEY_TRAINER_STATS_CACHE_TTL_DAYS = api_settings.get(
            "stats_cache_ttl_days", JOCKEY_TRAINER_STATS_CACHE_TTL_DAYS
        )

        # 인프라 설정
        global SMTP_SERVER, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, ADMIN_EMAIL
        infrastructure = global_settings.get("infrastructure", {})
        smtp = infrastructure.get("smtp", {})

        SMTP_SERVER = os.environ.get("SMTP_SERVER") or smtp.get("server", SMTP_SERVER)
        SMTP_PORT = int(os.environ.get("SMTP_PORT") or smtp.get("port", SMTP_PORT))
        SMTP_USER = os.environ.get("SMTP_USER") or smtp.get("user", SMTP_USER)
        SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD") or smtp.get(
            "password", SMTP_PASSWORD
        )
        ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL") or smtp.get(
            "admin_email", ADMIN_EMAIL
        )

        logger.info("System configurations loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load system configs: {e}")


def validate_system_settings() -> bool:
    """시스템 설정 값 유효성 검증"""
    errors = []

    # 필수 설정 검증
    if not KRA_SERVICE_KEY:
        errors.append("KRA_SERVICE_KEY가 설정되지 않았습니다.")

    if not os.path.exists(BASE_DATA_DIR):
        errors.append(f"기본 데이터 디렉토리가 존재하지 않습니다: {BASE_DATA_DIR}")

    if errors:
        for error in errors:
            logger.error(error)
        return False

    logger.info("System settings validated successfully")
    return True
