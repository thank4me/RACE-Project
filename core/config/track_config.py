"""
Track Configuration Module
트랙별 설정 및 파라미터 관리
"""

import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)

# [2] [v19.0] 통합 설정: 하드코딩된 기본값 및 트랙 지향 구조
TRACKS: dict[str, str] = {"S": "서울", "B": "부산경남", "J": "제주"}
TRACK_PREFIX_MAP: dict[str, str] = {"1": "S", "2": "J", "3": "B"}
TRACK_TIMEOUTS: dict[str, int] = {"DEFAULT": 15, "S": 20, "B": 20, "J": 30}

# 트랙별 RI 임계값
RI_THRESHOLDS: dict[str, dict[str, float]] = {
    "S": {"stable": 90.0, "warning": 75.0, "chaos": 60.0},
    "B": {"stable": 80.0, "warning": 65.0, "chaos": 45.0},
    "J": {"stable": 85.0, "warning": 70.0, "chaos": 55.0},
    "DEFAULT": {"stable": 80.0, "warning": 65.0, "chaos": 45.0},
}

# 트랙별 시나리오 임계값
SCENARIO_THRESHOLDS: dict[str, dict[str, float]] = {
    "S": {"dominant_gap": 15.0, "total_chaos_gap": 5.0},
    "B": {"dominant_gap": 12.0, "total_chaos_gap": 7.0},
    "J": {"dominant_gap": 10.0, "total_chaos_gap": 6.0},
    "DEFAULT": {"dominant_gap": 15.0, "total_chaos_gap": 5.0},
}

# 트랙별 시나리오 메시지
SCENARIO_MESSAGES: dict[str, dict[str, str]] = {
    "DEFAULT": {
        "no_data": "분석 불가",
        "track_dry_format": "건조({moisture}%)",
        "track_wet_format": "포화({moisture}%)",
        "dominant_horse": " [1강] {horse_name} 독주. {track_desc} 변수 적음.",
        "chaos_race": " [혼전] 상위권 박빙. {track_desc} 기수 역량 결정적.",
        "contested_race": " [경합] {horse_name} 우세하나 역전 가능.",
    }
}

# 트랙별 무게 임계값
HEAVY_WEIGHT_THRESHOLD: dict[str, float] = {
    "S": 530.0,
    "B": 530.0,
    "J": 350.0,
    "DEFAULT": 520.0,
}

# 트랙별 설정 딕셔너리
TRACK_SPEED_WEIGHTS: dict[str, Any] = {}
TRACK_CONDITION_PARAMS: dict[str, Any] = {}
TRACK_PHYSICAL_CONFIG: dict[str, Any] = {}
JEJU_WEIGHT_SCORING: dict[str, Any] = {}

SEOUL_GATE_WEIGHTS: dict[str, float] = {}
BUSAN_GATE_WEIGHTS: dict[str, float] = {}


def get_track_config(track_code: str) -> Dict[str, Any]:
    """
    트랙 코드에 따른 통합 설정 반환

    Args:
        track_code: 트랙 코드 ('S', 'B', 'J')

    Returns:
        통합된 트랙 설정 딕셔너리
    """
    # 기본값 설정
    config = {
        "track_name": TRACKS.get(track_code, "알수없음"),
        "timeout": TRACK_TIMEOUTS.get(track_code, TRACK_TIMEOUTS["DEFAULT"]),
        "ri_thresholds": RI_THRESHOLDS.get(track_code, RI_THRESHOLDS["DEFAULT"]),
        "scenario_thresholds": SCENARIO_THRESHOLDS.get(
            track_code, SCENARIO_THRESHOLDS["DEFAULT"]
        ),
        "scenario_messages": SCENARIO_MESSAGES.get(
            track_code, SCENARIO_MESSAGES["DEFAULT"]
        ),
        "heavy_weight_threshold": HEAVY_WEIGHT_THRESHOLD.get(
            track_code, HEAVY_WEIGHT_THRESHOLD["DEFAULT"]
        ),
    }

    logger.debug(f"Track config loaded for {track_code}: {config}")
    return config
