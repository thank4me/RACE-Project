"""
Strategy Configuration Module
전략 및 리스크 관리 설정
"""

import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)

# 전략 및 물리 파라미터 Skeleton (동적으로 채워짐)
QUANT_WEIGHTS: dict[str, float] = {
    "expert_rating": 0.5,
    "realtime_update": 0.3,
    "form_factor": 0.2,
    "track_condition": 0.1,
}

CORE_QUANT_STRATEGY: dict[str, Any] = {}
SLOT_STRATEGY: dict[str, Any] = {}
BACKTEST_STRATEGIES: dict[str, Any] = {}
CLASS_TIER_BONUS: dict[str, Any] = {}
JOCKEY_WIN_RATE_WEIGHTS: dict[str, Any] = {}
STABLE_SPIN_CONFIG: dict[str, Any] = {}
EFFICIENCY_RATIO_CONFIG: dict[str, Any] = {}
EXPERT_RELIABILITY: dict[str, float] = {}

# [v19.2] 전략 및 리스크 관리 설정
STRATEGY_SIGNALS: dict[str, Any] = {}
RISK_MGMT_CONFIG: dict[str, Any] = {}

# [v20.0] 새로운 전략 파라미터 그룹 추가
PACE_ANALYSIS_CONFIG: dict[str, Any] = {}
BIO_CYCLE_CONFIG: dict[str, Any] = {}
HUMAN_FACTORS_CONFIG: dict[str, Any] = {}
ENVIRONMENT_CONFIG: dict[str, Any] = {}
SCORING_WEIGHTS: dict[str, Any] = {}  # [v20.3] 새로운 스코어링 가중치 그룹 추가

# 전략 기본값
RELIABILITY_PENALTY = 5.0
OPTIMAL_WEIGHT_BONUS = 20.0
FIGHTING_WEIGHT_BONUS = 18.0

# 데이터 처리 설정
DATA_STAGES: list[str] = ["PRELIM", "REALTIME", "FINAL", "POST_RACE"]
ELITE_THRESHOLDS: dict[str, float] = {"jockey": 0.18, "trainer": 0.15, "bonus": 10.0}


def load_strategy_configs(global_settings: Dict[str, Any]) -> None:
    """
    전역 설정에서 전략 관련 설정 로드

    Args:
        global_settings: 전역 설정 딕셔너리
    """
    try:
        strategy_defaults = global_settings.get("strategy_defaults", {})

        # 기본값 업데이트
        global RELIABILITY_PENALTY
        global OPTIMAL_WEIGHT_BONUS
        global FIGHTING_WEIGHT_BONUS

        RELIABILITY_PENALTY = strategy_defaults.get(
            "reliability_penalty", RELIABILITY_PENALTY
        )
        OPTIMAL_WEIGHT_BONUS = strategy_defaults.get(
            "optimal_weight_bonus", OPTIMAL_WEIGHT_BONUS
        )
        FIGHTING_WEIGHT_BONUS = strategy_defaults.get(
            "fighting_weight_bonus", FIGHTING_WEIGHT_BONUS
        )

        logger.info("Strategy configurations loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load strategy configs: {e}")
