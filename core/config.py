# KRA QUAD v5.8.7 전략 파라미터 및 시스템 전역 설정
import logging
import os
from contextlib import contextmanager
from typing import Any, Dict, Iterator

from core.config.strategy_config import (
    load_strategy_configs,
)
from core.config.system_config import (
    BASE_DATA_DIR,
    KRA_SERVICE_KEY,
    load_system_configs,
)
from core.config_loader import ConfigLoader

# 로깅 설정
logger = logging.getLogger(__name__)


def _load_global_settings() -> Dict[str, Any]:
    """전역 설정 로딩 및 기본값 설정"""
    try:
        settings = ConfigLoader.load(
            "GLOBAL_CONFIG", default={}, file_name="global_config.json"
        )
        logger.info("Global settings loaded successfully")
        return settings
    except (IOError, ValueError, TypeError) as e:
        logger.exception("Failed to load global settings")
        logger.warning("Falling back to empty default configuration")
        return {}


# [1] 전역 설정 로드 및 개별 설정 초기화
GLOBAL_SETTINGS: Dict[str, Any] = _load_global_settings()

# 시스템 설정 로드
if GLOBAL_SETTINGS:
    load_system_configs(GLOBAL_SETTINGS)
    load_strategy_configs(GLOBAL_SETTINGS)
else:
    logger.critical("Running with empty configuration - system may not operate correctly")


@contextmanager
def track_context(track_code: str) -> Iterator[Dict[str, Any]]:
    """
    [v19.0] 경기장별 특화 설정을 컨텍스트 범위 내에서 로드합니다.
    사용법:
        with config.track_context("J") as spec:
            # spec 데이터를 전역 변수에 임시 매핑하여 엔진에서 사용 가능하게 함
    """
    spec = None
    try:
        spec = ConfigLoader.load_track_config(track_code)
        yield spec
    finally:
        # Context cleanup will be handled automatically by ConfigLoader scope management
        pass


def reload_all_configs() -> None:
    """[v19.0] 레거시 로직 제거됨. ConfigLoader 캐시 초기화만 수행."""
    ConfigLoader.reset_cache_mtime()
    logging.info("Hot-Reload: Config cache invalidated.")


def validate_settings() -> bool:
    """설정 값 유효성 검증"""
    errors: list[str] = []

    # 필수 설정 검증
    if not KRA_SERVICE_KEY or not isinstance(KRA_SERVICE_KEY, str) or len(KRA_SERVICE_KEY.strip()) < 10:
        errors.append("KRA_SERVICE_KEY가 유효하지 않거나 설정되지 않았습니다.")

    if not os.path.isdir(BASE_DATA_DIR):
        try:
            os.makedirs(BASE_DATA_DIR, exist_ok=True)
            logger.info(f"Created missing data directory: {BASE_DATA_DIR}")
        except OSError as e:
            errors.append(f"기본 데이터 디렉토리에 접근할 수 없습니다: {BASE_DATA_DIR} (오류: {e})")

    if errors:
        for error in errors:
            logger.critical("VALIDATION FAILED: %s", error)
        return False

    logger.info("All settings validated successfully")
    return True


# 초기 설정 검증
validate_settings()
