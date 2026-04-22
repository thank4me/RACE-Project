"""
Closer Analysis Extractor: 클로저 분석 모듈
"""

from typing import Any, Dict, List, TypedDict


class CloserPotential(TypedDict):
    """클로저 잠재력 분석 결과"""
    pace_congestion_index: float
    g1f_relative_rank: float
    position_gain_index: float
    stamina_decay_factor: float
    pass_ability: float
    closer_potential_score: float


# 상수 정의
DEFAULT_NEUTRAL_VALUE = 0.5
MIN_RANK_VALUE = 0.1
MAX_HORSES_IN_RACE = 12
POSITION_GAIN_SCALE = 10.0
PASS_ABILITY_MULTIPLIER = 1.2
DEFAULT_MISSING_ORD = 10


class CloserAnalysisExtractor:
    """클로저 분석기
    
    말의 과거 경주 기록을 기반으로 후반 추입 가능성을 정량화합니다.
    모든 지표는 0.0 ~ 1.0 범위로 정규화됩니다.
    """

    def __init__(self, base_extractor: Any) -> None:
        self.base = base_extractor

    def analyze_closer_potential(
        self, hr_no: str, race_date: str, all_entries: List[Dict[str, Any]]
    ) -> CloserPotential:
        """클로저 잠재력 분석: 후반 추입 가능성 산출
        
        Args:
            hr_no: 말 고유 번호
            race_date: 대상 경주 일자 (분석 대상 날짜 이후 기록은 제외)
            all_entries: 당일 경주 출전마 전체 목록
            
        Returns:
            정규화된 클로저 지표 딕셔너리 (0.0 ~ 1.0 범위)
        """
        history = self.base.db_helper.get_historical_results(hr_no, limit=5, target_date=race_date)
        
        if not history:
            return {
                "pace_congestion_index": DEFAULT_NEUTRAL_VALUE,
                "g1f_relative_rank": DEFAULT_NEUTRAL_VALUE,
                "position_gain_index": DEFAULT_NEUTRAL_VALUE,
                "stamina_decay_factor": DEFAULT_NEUTRAL_VALUE,
                "pass_ability": DEFAULT_NEUTRAL_VALUE,
                "closer_potential_score": DEFAULT_NEUTRAL_VALUE,
            }

        # 1. Position Gain Index (첫 코너 -> 결승선 순위 상승 폭 평균)
        gains: List[int] = []
        for result in history:
            s1f_ord = result.get("s1f_ord")
            finish_ord = result.get("ord")
            if s1f_ord is not None and finish_ord is not None:
                gains.append(s1f_ord - finish_ord)
        
        if gains:
            avg_gain = sum(gains) / len(gains)
            pos_gain = max(0.0, min(1.0, DEFAULT_NEUTRAL_VALUE + (avg_gain / POSITION_GAIN_SCALE)))
        else:
            pos_gain = DEFAULT_NEUTRAL_VALUE

        # 2. G1F Relative Rank (첫 코너 통과 순위 평균)
        g1f_ranks: List[int] = []
        for result in history:
            g1f_ord = result.get("g1f_ord")
            if g1f_ord is not None:
                g1f_ranks.append(g1f_ord)
        
        if g1f_ranks:
            avg_g1f_rank = sum(g1f_ranks) / len(g1f_ranks)
            g1f_score = max(MIN_RANK_VALUE, 1.0 - (avg_g1f_rank / MAX_HORSES_IN_RACE))
        else:
            g1f_score = DEFAULT_NEUTRAL_VALUE

        return {
            "pace_congestion_index": DEFAULT_NEUTRAL_VALUE,  # TODO: 실시간 게이트 정보 연동 필요
            "g1f_relative_rank": round(g1f_score, 3),
            "position_gain_index": round(pos_gain, 3),
            "stamina_decay_factor": DEFAULT_NEUTRAL_VALUE,
            "pass_ability": round(min(1.0, pos_gain * PASS_ABILITY_MULTIPLIER), 3),
            "closer_potential_score": round((pos_gain + g1f_score) / 2, 3),
        }
