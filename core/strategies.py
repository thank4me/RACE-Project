import math
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, cast

from core import config
from core.models import FactorResult, ScoringContext


class BaseFactorStrategy(ABC):
    """Abstract base class for all scoring strategies."""

    @abstractmethod
    def calculate(self, horse: Dict[str, Any], ctx: ScoringContext) -> FactorResult:
        """Calculates scores for a specific category.

        Args:
            horse: Current horse data.
            ctx: Shared race context.

        Returns:
            FactorResult containing category scores.
        """
        pass


class PhysicalDynamicStrategy(BaseFactorStrategy):
    """Strategy for physical attributes and track dynamics."""

    def calculate(self, horse: Dict[str, Any], ctx: ScoringContext) -> FactorResult:
        """Applies weight-class, moisture, and payload efficiency logic."""
        # Logic moved from engine.py private methods
        scores = {
            "dry_heavy_penalty": self._get_dry_heavy(horse, ctx),
            "efficiency_ratio_penalty": self._get_efficiency(horse, ctx),
            "optimal_weight_bonus": horse.get("optimal_bonus", 0.0),  # Simplified
        }
        return FactorResult(category="physical_dynamic", scores=scores)

    def _get_dry_heavy(self, horse: Dict[str, Any], ctx: ScoringContext) -> float:
        """Atomic calculation for moisture-based weight penalties."""
        DRY_HEAVY_PENALTY = -22.0
        HEAVY_WEIGHT_THRESHOLD = 530.0
        DEFAULT_DRY_MOISTURE_LEVEL = 7.0

        try:
            track_config = self._get_track_condition_config(ctx)
            dry_level = cast(float, track_config.get("dry_moisture_level", DEFAULT_DRY_MOISTURE_LEVEL))
            weight = cast(float, horse.get("actual_weight", 0.0))

            if ctx.moisture > dry_level:
                return 0.0
            if weight < HEAVY_WEIGHT_THRESHOLD:
                return 0.0
            
            return DRY_HEAVY_PENALTY

        except (TypeError, ValueError, AttributeError) as e:
            raise ValueError(f"Failed to calculate dry heavy penalty: {str(e)}") from e

    def _get_efficiency(self, horse: Dict[str, Any], ctx: ScoringContext) -> float:
        """Atomic calculation for payload/weight efficiency."""
        EFFICIENCY_PENALTY = -15.0
        DEFAULT_EFFICIENCY_THRESHOLD = 0.12
        MIN_WEIGHT_SAFETY = 0.001

        try:
            weight = cast(float, horse.get("actual_weight", 0.0))
            if weight <= MIN_WEIGHT_SAFETY:
                return 0.0
            
            payload = cast(float, horse.get("actual_payload", 0.0))
            efficiency_ratio = payload / weight

            threshold = self._get_efficiency_threshold(ctx)
            return EFFICIENCY_PENALTY if efficiency_ratio > threshold else 0.0

        except (TypeError, ValueError, AttributeError, ZeroDivisionError) as e:
            raise ValueError(f"Failed to calculate efficiency: {str(e)}") from e


    def _get_track_condition_config(self, ctx: ScoringContext) -> Dict[str, Any]:
        """Retrieve track condition parameters with fallback to global config."""
        track_config = ctx.track_config.get("physics", {}).get("condition_params", {})
        if not track_config:
            track_config = config.TRACK_CONDITION_PARAMS.get(ctx.track_code, {})
        return cast(Dict[str, Any], track_config)

    def _get_efficiency_threshold(self, ctx: ScoringContext) -> float:
        """Retrieve efficiency ratio threshold with fallback to global config."""
        threshold = ctx.track_config.get("physics", {}).get("efficiency_threshold")
        if threshold is None:
            threshold = config.EFFICIENCY_RATIO_CONFIG.get(ctx.track_code, 0.12)
        return cast(float, threshold)


class RecentPerformanceStrategy(BaseFactorStrategy):
    """Strategy for recent form and biological cycles."""

    def calculate(self, horse: Dict[str, Any], ctx: ScoringContext) -> FactorResult:
        """Applies fighting weight and break-trap logic."""
        try:
            # [v21.11] 전적 데이터, 기수/조교사 시너지 및 교체 영향도 반영
            rating_score = float(horse.get("rating", 0)) * 0.5
            win_count_bonus = float(horse.get("recent_year_1st", 0)) * 3.0
            prize_momentum = math.log10(float(horse.get("total_prize", 0)) + 1) * 2.0

            # 기수 및 조교사 승률 기반 시너지 계산
            jk_rate = float(horse.get("jockey_recent_win_rate", 0.0))
            tr_rate = float(horse.get("trainer_recent_win_rate", 0.0))
            human_power = (jk_rate + tr_rate) * 50.0

            # [v21.10] 트랙별 특화 임계값 적용 (제주 등 승률 편차 대응)
            elite_cfg = ctx.track_config.get("human_factors", {}).get(
                "elite_thresholds"
            )
            if not elite_cfg:
                elite_cfg = config.ELITE_THRESHOLDS

            synergy_bonus = 0.0
            if jk_rate >= elite_cfg.get("jockey", 0.18) and tr_rate >= elite_cfg.get(
                "trainer", 0.15
            ):
                synergy_bonus = elite_cfg.get("bonus", 10.0)

            # [v21.11] 기수 교체(Jockey Change) 승률 차이 반영
            prev_jk_rate = float(horse.get("prev_jockey_recent_win_rate", 0.0))
            jk_change_impact = (
                (jk_rate - prev_jk_rate) * 50.0 if prev_jk_rate > 0.0 else 0.0
            )

            scores = {
                "rating_power": rating_score,
                "recent_win_momentum": win_count_bonus,
                "prize_factor": prize_momentum,
                "human_synergy": round(human_power + synergy_bonus, 2),
                "jockey_change_benefit": round(jk_change_impact, 2),
            }
            return FactorResult(category="recent_performance", scores=scores)
        except (TypeError, ValueError, AttributeError, ArithmeticError) as e:
            raise ValueError(f"Failed to calculate recent performance: {str(e)}") from e
