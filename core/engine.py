import logging
import math
from typing import Any, Dict, List, Optional, cast

from core import config
from core.models import FactorResult, ScoringContext
from core.strategies import PhysicalDynamicStrategy, RecentPerformanceStrategy

# 로깅 설정
logger = logging.getLogger(__name__)


class KRAQuantEngine:
    """
    [v20.3] Strategy-Based Quant Engine.
    Acts as a Strategy Executor for modular scoring factors.
    """

    def __init__(self, track_config: Optional[Dict[str, Any]] = None) -> None:
        """
        퀀트 엔진 초기화

        Args:
            track_config: 트랙별 설정 (Optional)
        """
        self.track_config = track_config or {}
        # Register strategies (In Phase 2, this can be moved to a Registry/Factory)
        self.strategies = [PhysicalDynamicStrategy(), RecentPerformanceStrategy()]
        logger.info("KRAQuantEngine initialized")

    def rank_horses(
        self, race_data: Dict[str, Any], mode: str = "final"
    ) -> Dict[str, Any]:
        """
        마필 순위를 계산합니다.

        Args:
            race_data: 경주 데이터
            mode: 계산 모드 (기본값: 'final')

        Returns:
            Dict: 순위 정보 (top_4, reserve, scenario, ri_info, all_ranked)

        Raises:
            ValueError: 입력 데이터가 유효하지 않은 경우
        """
        if not race_data:
            logger.error("Empty race data provided")
            raise ValueError("Race data cannot be empty")

        horses = race_data.get("horses", [])
        if not horses:
            logger.warning("No horses in race data")
            return {"top_4": [], "reserve": [], "scenario": "No Data"}

        try:
            ctx = self._build_context(race_data, horses)
            scored_horses = []

            for horse in horses:
                try:
                    raw_results = [
                        strat.calculate(horse, ctx) for strat in self.strategies
                    ]
                    score = self._integrate_scores(raw_results, ctx.track_code)

                    horse["score"] = round(score, 2)
                    horse["win_probability"] = self._map_score_to_probability(
                        score, ctx.track_code
                    )
                    scored_horses.append(horse)
                    logger.debug(
                        f"Scored horse {horse.get('name', 'unknown')}: {score:.2f}"
                    )
                except Exception as e:
                    logger.error(
                        f"Failed to score horse {horse.get('name', 'unknown')}: {e}"
                    )
                    continue

            if not scored_horses:
                logger.error("No horses could be scored")
                return {"top_4": [], "reserve": [], "scenario": "Scoring Failed"}

            result = self._finalize_rankings(scored_horses, ctx)
            logger.info(f"Ranking completed: {len(scored_horses)} horses processed")
            return result

        except Exception as e:
            logger.error(f"Failed to rank horses: {e}")
            raise ValueError(f"Ranking failed: {e}") from e

    def _build_context(
        self, race_data: Dict[str, Any], horses: List[Dict[str, Any]]
    ) -> ScoringContext:
        """
        통합된 ScoringContext 객체를 생성합니다.

        Args:
            race_data: 경주 데이터
            horses: 마필 리스트

        Returns:
            ScoringContext: 스코어링 컨텍스트 객체

        Raises:
            ValueError: 필수 데이터가 누락된 경우
        """
        if not race_data or not horses:
            logger.error("Invalid input for context building")
            raise ValueError("Race data and horses list cannot be empty")

        info = race_data.get("race_info", {})
        if not info:
            logger.warning("No race_info found, using defaults")

        return ScoringContext(
            track_code=info.get("track_code", "S"),
            moisture=float(info.get("actual_moisture", 8.0)),
            distance=int(info.get("distance", 1200)),
            all_horses=horses,
            race_info=info,
            track_config=self.track_config,
        )

    def _integrate_scores(self, results: List[FactorResult], track_code: str) -> float:
        """
        가중치를 적용하여 점수를 통합합니다.

        Args:
            results: 전략 실행 결과 리스트
            track_code: 트랙 코드

        Returns:
            float: 통합 점수

        Raises:
            ValueError: 가중치 설정이 유효하지 않은 경우
        """
        if not results:
            logger.error("Empty results provided for score integration")
            raise ValueError("Results list cannot be empty")

        weights = self._get_scoring_weights(track_code)
        total = 0.0

        for res in results:
            if not self._is_valid_factor_result(res):
                continue

            category_sum = sum(res.scores.values())
            weight = self._get_category_weight(res.category, weights)
            contribution = category_sum * weight
            
            total += contribution
            logger.debug(
                f"Score integration: {res.category} = {category_sum:.3f} * {weight:.3f} = {contribution:.3f}"
            )

        logger.debug(f"Final integrated score: {total:.2f}")
        return total

    def _get_scoring_weights(self, track_code: str) -> Dict[str, float]:
        """
        스코어링 가중치를 조회합니다. 인스턴스 설정을 우선하고 없을 경우 전역 설정을 사용합니다.

        Args:
            track_code: 트랙 코드

        Returns:
            Dict[str, float]: 카테고리별 가중치 맵

        Raises:
            ValueError: 가중치를 찾을 수 없는 경우
        """
        weights = cast(Dict[str, float], self.track_config.get("scoring", {}).get("weights", {}))
        if weights:
            return weights

        weights = cast(Dict[str, float], config.SCORING_WEIGHTS.get(
            track_code, config.SCORING_WEIGHTS.get("DEFAULT", {})
        ))

        if not weights:
            logger.error(f"No weights found for track {track_code}")
            raise ValueError(f"No scoring weights configured for track {track_code}")

        return weights

    def _is_valid_factor_result(self, result: Optional[FactorResult]) -> bool:
        """
        FactorResult 객체가 유효한지 검증합니다.

        Args:
            result: 검증할 결과 객체

        Returns:
            bool: 유효하면 True, 아니면 False
        """
        if not result or not result.scores:
            logger.warning("Empty or invalid factor result encountered")
            return False
        return True

    def _get_category_weight(self, category: str, weights: Dict[str, float]) -> float:
        """
        카테고리별 가중치를 조회합니다. 누락된 카테고리에 대해 경고를 로깅합니다.

        Args:
            category: 조회할 카테고리
            weights: 가중치 맵

        Returns:
            float: 카테고리 가중치 (없을 경우 0.0)
        """
        if category not in weights:
            logger.warning(f"No weight defined for category '{category}', using 0.0")
        return weights.get(category, 0.0)

    def _finalize_rankings(
        self, scored_horses: List[Dict[str, Any]], ctx: ScoringContext
    ) -> Dict[str, Any]:
        """
        마필 순위를 최종화하고 시나리오 및 RI 정보를 생성합니다.

        Args:
            scored_horses: 점수가 계산된 마필 리스트
            ctx: 스코어링 컨텍스트

        Returns:
            Dict: 최종 순위 정보
        """
        if not scored_horses:
            logger.error("No scored horses provided for finalization")
            raise ValueError("Scored horses list cannot be empty")

        scored_horses.sort(key=lambda x: x["score"], reverse=True)
        top_4 = scored_horses[:4]

        result = {
            "top_4": top_4,
            "scenario": self._determine_scenario(top_4, ctx.moisture, ctx.track_code),
            "ri_info": self.calculate_ri(top_4, ctx.track_code),
            "all_ranked": scored_horses,
        }

        logger.info(f"Final rankings: {[h.get('name', 'unknown') for h in top_4]}")
        return result

    def _map_score_to_probability(self, score: float, track_code: str) -> float:
        """
        로지스틱 매핑을 사용하여 점수를 확률로 변환합니다.

        Args:
            score: 변환할 점수
            track_code: 트랙 코드

        Returns:
            float: 승률 (0.0 ~ 1.0)

        Raises:
            ValueError: 로지스틱 매개변수가 유효하지 않은 경우
        """
        sig_cfg = self.track_config.get("strategy_signals", {}).get("execution", {})
        if not sig_cfg:
            sig_cfg = config.STRATEGY_SIGNALS.get(track_code, {}).get("execution", {})

        try:
            k = float(sig_cfg.get("logistic_k", 0.12))
            x0 = float(sig_cfg.get("logistic_x0", 35.0))

            if k <= 0:
                raise ValueError(f"Invalid logistic_k: {k}")

            result = round(1.0 / (1.0 + math.exp(-k * (score - x0))), 4)
            logger.debug(f"Score to probability: {score} -> {result} (k={k}, x0={x0})")
            return result
        except OverflowError:
            logger.warning(f"Overflow in logistic mapping for score {score}")
            return 1.0 if score > x0 else 0.0
        except Exception as e:
            logger.error(f"Failed to map score to probability: {e}")
            raise ValueError(f"Probability mapping failed: {e}") from e

    def calculate_ri(
        self, top_4: List[Dict[str, Any]], track_code: str
    ) -> Dict[str, Any]:
        """
        신뢰도 지수(RI)를 계산합니다.

        Args:
            top_4: 상위 4위 마필 리스트
            track_code: 트랙 코드

        Returns:
            Dict: 신뢰도 지수 정보 (score, level, desc)

        Raises:
            ValueError: 데이터가 유효하지 않은 경우
        """
        if not top_4 or len(top_4) < 4:
            logger.warning("Insufficient data for RI calculation")
            return {"score": 0, "level": "S4 (PASS)", "desc": "데이터 부족"}

        try:
            s1, s2, s4 = top_4[0]["score"], top_4[1]["score"], top_4[3]["score"]
            gap_12, total_gap = s1 - s2, s1 - s4
            logger.debug(
                f"RI calculation gaps: gap_12={gap_12:.2f}, total_gap={total_gap:.2f}"
            )

            # [DI] 주입된 설정을 우선적으로 참조
            track_info = self.track_config.get("track_info", {})
            ri_cfg = track_info.get("ri_thresholds")
            if not ri_cfg:
                ri_cfg = config.RI_THRESHOLDS.get(
                    track_code, config.RI_THRESHOLDS.get("DEFAULT", {})
                )

            scenario_cfg = track_info.get("scenario_thresholds")
            if not scenario_cfg:
                scenario_cfg = config.SCENARIO_THRESHOLDS.get(
                    track_code, config.SCENARIO_THRESHOLDS.get("DEFAULT", {})
                )

            if gap_12 >= scenario_cfg.get("dominant_gap", 15.0):
                ri_result = {
                    "score": ri_cfg.get("stable", 85.0),
                    "level": "S1",
                    "desc": "축마 압도",
                }
            elif total_gap <= scenario_cfg.get("total_chaos_gap", 5.0):
                ri_result = {
                    "score": ri_cfg.get("chaos", 45.0),
                    "level": "S3",
                    "desc": "초혼전 주의",
                }
            else:
                ri_result = {
                    "score": ri_cfg.get("warning", 60.0),
                    "level": "S2",
                    "desc": "일반 경합",
                }

            logger.info(f"RI calculated: {ri_result}")
            return ri_result

        except Exception as e:
            logger.error(f"Failed to calculate RI: {e}")
            raise ValueError(f"RI calculation failed: {e}") from e

    def _determine_scenario(
        self, top_4: List[Dict[str, Any]], moisture: float, track_code: str
    ) -> str:
        """Generates a natural language scenario based on track and gaps."""
        track_info = self.track_config.get("track_info", {})
        scenario_cfg = track_info.get("scenario_thresholds")
        if not scenario_cfg:
            scenario_cfg = config.SCENARIO_THRESHOLDS.get(
                track_code, config.SCENARIO_THRESHOLDS.get("DEFAULT", {})
            )

        messages = track_info.get("scenario_messages")
        if not messages:
            messages = config.SCENARIO_MESSAGES.get(
                track_code, config.SCENARIO_MESSAGES.get("DEFAULT", {})
            )

        if not top_4:
            return str(messages.get("no_data", "분석 불가"))

        gap = top_4[0]["score"] - top_4[1]["score"]

        # 주로 상태 메시지 결정 (config.TRACK_CONDITION_PARAMS 참조)
        tc_params = self.track_config.get("physics", {}).get("condition_params", {})
        if not tc_params:
            tc_params = config.TRACK_CONDITION_PARAMS.get(track_code, {})

        dry_moisture_level = tc_params.get("dry_moisture_level", 7.0)
        track_desc = (
            cast(str, messages.get("track_dry_format", "건조({moisture}%)")).format(
                moisture=moisture
            )
            if moisture <= dry_moisture_level
            else cast(
                str, messages.get("track_wet_format", "포화({moisture}%)")
            ).format(moisture=moisture)
        )

        if gap >= scenario_cfg.get("dominant_gap", 15.0):
            return cast(
                str,
                messages.get(
                    "dominant_horse",
                    " [1강] {horse_name} 독주. {track_desc} 변수 적음.",
                ),
            ).format(horse_name=top_4[0]["name"], track_desc=track_desc)
        if gap <= scenario_cfg.get("total_chaos_gap", 5.0):
            return cast(
                str,
                messages.get(
                    "chaos_race",
                    " [혼전] 상위권 박빙. {track_desc} 기수 역량 결정적.",
                ),
            ).format(track_desc=track_desc)
        return cast(
            str,
            messages.get("contested_race", " [경합] {horse_name} 우세하나 역전 가능."),
        ).format(horse_name=top_4[0]["name"], track_desc=track_desc)
