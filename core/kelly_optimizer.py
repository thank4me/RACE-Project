from typing import Any, Dict, List, Optional, TypedDict

import numpy as np


class BettingFilters(TypedDict):
    ev_min: float
    win_prob_min: float
    max_bet_fraction: float


class KellyOptimizer:
    """
    KRA Quant Engine [Phase 4] - Tier 3: Value Bet & Kelly Criterion
    단순한 승률 예측이 아니라 '시장(배당판)'과 싸워서 기대수익(EV)이
    0 이상인 베팅만 포착합니다.
    (Tier 1, Tier 2 모델의 예측치를 최종 필터링하는 파이널 게이트 역할)

    [v25.1] Enhanced with dynamic filtering and multi-bet strategies
    """

    # Magic numbers extracted as named constants
    MINIMUM_VALID_ODDS = 1.0
    MARKET_ADVANTAGE_MARGIN = 0.03
    DEFAULT_KELLY_FRACTION = 0.5

    # Default filter thresholds (can be overridden by dynamic filters)
    DEFAULT_FILTERS: BettingFilters = {
        "ev_min": 0.1,  # Minimum Expected Value threshold
        "win_prob_min": 0.08,  # Minimum acceptable win probability
        "max_bet_fraction": 0.05,  # Maximum 5% of bankroll per bet
    }

    def __init__(self, kelly_fraction: float = DEFAULT_KELLY_FRACTION):
        # Full Kelly는 리스크가 너무 크므로 보통 Half-Kelly(0.5)나
        # Quarter-Kelly(0.25) 사용
        self.kelly_fraction = kelly_fraction
        self.calibrator = None

        # Lazy imported modules cache
        self._calibration_module: Optional[Any] = None

    def analyze_bet_value(
        self,
        model_win_prob: float,
        win_odds: float,
        race_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        단승식(Win) 배당을 기준으로, 이 베팅이 거시적으로 돈을 벌어다 주는지 분석합니다.

        [v25.1] Enhanced with dynamic filtering based on race context

        Args:
            model_win_prob: AI 모델이 예측한 해당 마필의 실제 우승 확률 (0.0 ~ 1.0)
            win_odds: 현장 배당판의 단승식 배당률 (예: 4.5배)
            race_context: Race context for dynamic filtering

        Returns:
            Dictionary with calculation results and betting recommendation
        """
        # Input validation
        if not 0.0 <= model_win_prob <= 1.0:
            raise ValueError(f"Win probability must be between 0 and 1, got {model_win_prob}")
        if win_odds < self.MINIMUM_VALID_ODDS:
            return {
                "model_prob": model_win_prob,
                "market_prob": 1.0,
                "ev": -1.0,
                "kelly_pct": 0.0,
                "is_value_bet": False,
                "ev_threshold": self.DEFAULT_FILTERS["ev_min"],
                "prob_threshold": self.DEFAULT_FILTERS["win_prob_min"],
                "max_bet_fraction": self.DEFAULT_FILTERS["max_bet_fraction"],
            }

        # Get appropriate filters for this context (NO SIDE EFFECTS - pure function)
        filters = self._get_applicable_filters(race_context)

        # 내재 승률 (시장이 생각하는 대중의 승률)
        market_prob = 1.0 / win_odds

        # 기대 수익 (EV = 이길확률 * (배당-1) - 질확률 * 1)
        # EV가 양수라면 장기적으로 베팅할 가치가 있음.
        net_odds_multiplier = win_odds - 1.0
        expected_value = (model_win_prob * net_odds_multiplier) - (1.0 - model_win_prob)

        # 켈리 베팅 공식: f* = EV / net_odds_multiplier
        raw_kelly = expected_value / net_odds_multiplier
        adjusted_kelly = max(0.0, raw_kelly * self.kelly_fraction)

        # Apply maximum bet fraction limit
        max_bet_fraction = filters["max_bet_fraction"]
        adjusted_kelly = min(adjusted_kelly, max_bet_fraction)

        # 밸류 벳 감별 with dynamic thresholds
        is_value_bet = (
            model_win_prob > market_prob + self.MARKET_ADVANTAGE_MARGIN
            and expected_value > filters["ev_min"]
            and model_win_prob > filters["win_prob_min"]
        )

        return {
            "model_prob": model_win_prob,
            "market_prob": market_prob,
            "ev": expected_value,
            "kelly_pct": adjusted_kelly * 100.0,  # 백분율(%) 표기
            "is_value_bet": is_value_bet,
            "ev_threshold": filters["ev_min"],
            "prob_threshold": filters["win_prob_min"],
            "max_bet_fraction": max_bet_fraction,
        }

    def convert_rank_score_to_prob(self, scores: List[float]) -> List[float]:
        """
        다중 클래스(Ranker 혹은 회귀)에서 나온 특정 경주의 예측 점수 배열을
        Softmax 함수를 통해 총합 100%의 확률(Probability) 단위로 치환합니다.
        """
        try:
            exp_scores = np.exp(scores - np.max(scores))  # 오버플로우 방지
            probs = exp_scores / exp_scores.sum()
            return [float(x) for x in probs]
        except Exception as e:
            raise ValueError(f"Failed to convert scores to probabilities: {e}")

    def _get_applicable_filters(self, race_context: Optional[Dict[str, Any]]) -> BettingFilters:
        """
        Get appropriate betting filters for given race context.
        PURE FUNCTION: No side effects, does not modify instance state.

        Args:
            race_context: Optional race metadata

        Returns:
            Filter thresholds applicable for this context
        """
        if not race_context:
            return self.DEFAULT_FILTERS

        # Cache module import to avoid repeated import attempts
        if self._calibration_module is None:
            try:
                from scripts import calibration
                self._calibration_module = calibration
            except ImportError:
                # Mark as failed so we don't try importing again
                self._calibration_module = False

        if self._calibration_module:
            try:
                filters = self._calibration_module.calculate_dynamic_betting_filters(race_context)
                # Type casting to satisfy TypedDict contract
                return BettingFilters(
                    ev_min=float(filters.get("ev_min", self.DEFAULT_FILTERS["ev_min"])),
                    win_prob_min=float(filters.get("win_prob_min", self.DEFAULT_FILTERS["win_prob_min"])),
                    max_bet_fraction=float(filters.get("max_bet_fraction", self.DEFAULT_FILTERS["max_bet_fraction"])),
                )
            except Exception:
                # Fall through to defaults on any calculation failure
                pass

        return self.DEFAULT_FILTERS

    def set_calibrator(self, calibrator: Any) -> None:
        """
        Set enhanced calibrator for probability calibration

        Args:
            calibrator: EnhancedCalibrator instance
        """
        self.calibrator = calibrator

    def calibrate_probabilities(self, raw_scores: List[float]) -> List[float]:
        """
        Calibrate raw model scores using enhanced calibration

        Args:
            raw_scores: Raw model scores

        Returns:
            Calibrated probabilities
        """
        if self.calibrator is None:
            # Fallback to softmax if no calibrator set
            return self.convert_rank_score_to_prob(raw_scores)

        try:
            probas = self.calibrator.predict_proba(np.array(raw_scores))
            return [float(p[1]) for p in probas]  # Return win probabilities
        except Exception as e:
            raise ValueError(f"Failed to calibrate probabilities: {e}")

    def generate_betting_combinations(
        self, top_horses: List[Dict[str, Any]], max_exin: int = 5, max_trio: int = 3
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Generate EXIN (복승) and TRIO (3복) betting combinations

        Args:
            top_horses: List of top horses with probabilities and odds
            max_exin: Maximum number of EXIN combinations
            max_trio: Maximum number of TRIO combinations

        Returns:
            Dictionary with exin and trio combinations
        """
        try:
            from scripts.calibration import (
                generate_exin_betting_combinations,
                generate_trio_betting_combinations,
            )

            exin_combs = generate_exin_betting_combinations(top_horses, max_exin)
            trio_combs = generate_trio_betting_combinations(top_horses, max_trio)

            return {"exin": exin_combs, "trio": trio_combs}
        except ImportError:
            return {"exin": [], "trio": []}
