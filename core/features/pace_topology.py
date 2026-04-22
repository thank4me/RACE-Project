"""
Pace Topology Extractor: 페이스 토폴로지 분석 모듈
이 모듈은 말의 경주 패턴을 초반/중반/후반 구간으로 분해하여
고유한 페이스 프로필을 생성합니다.
"""

from typing import Any, Dict, List, Final
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class PaceTopologyResult:
    """페이스 토폴로지 분석 결과"""
    early_speed_score: float
    mid_stamina_score: float
    final_sprint_score: float
    pace_consistency: float
    pace_topology_pattern: str


class PaceTopologyExtractor:
    """페이스 토폴로지 분석기"""
    
    # 상수 정의: 매직넘버 제거
    _DEFAULT_HISTORY_LIMIT: Final[int] = 5
    _DEFAULT_RANK: Final[float] = 8.0
    _MAX_RANK_NORM: Final[float] = 12.0
    _RANK_GAIN_SCALE: Final[float] = 10.0
    _CONSISTENCY_SCALE: Final[float] = 5.0
    _MIN_SCORE: Final[float] = 0.1
    _NEUTRAL_SCORE: Final[float] = 0.5
    _PATTERN_THRESHOLD: Final[float] = 0.7

    def __init__(self, base_extractor: Any) -> None:
        self.base = base_extractor

    def compute_historical_pace_z(self, history: List[Dict[str, Any]]) -> float:
        """역사적 페이스 Z-score 계산"""
        if len(history) < 2:
            return 0.0

        pace_values = [race.get("pace_value", 0.0) for race in history]
        mean_pace = np.mean(pace_values)
        std_pace = np.std(pace_values)

        if std_pace == 0:
            return 0.0

        last_pace = pace_values[-1]
        z_score = float((last_pace - mean_pace) / std_pace)
        return round(z_score, 3)

    def analyze_pace_topology(self, hr_no: str, race_date: str) -> Dict[str, Any]:
        """페이스 토폴로지 분석: 초반/중반/후반 페이스 점수 산출"""
        history = self.base.db_helper.get_historical_results(
            hr_no, 
            limit=self._DEFAULT_HISTORY_LIMIT, 
            target_date=race_date
        )
        
        if not history:
            return self._create_neutral_result().__dict__

        early_speed = self._calculate_early_speed_score(history)
        final_sprint = self._calculate_final_sprint_score(history)
        consistency = self._calculate_pace_consistency(history)
        pattern = self._classify_pace_pattern(early_speed, final_sprint)

        result = PaceTopologyResult(
            early_speed_score=round(early_speed, 3),
            mid_stamina_score=self._NEUTRAL_SCORE,  # TODO: 데이터 보강 필요
            final_sprint_score=round(final_sprint, 3),
            pace_consistency=round(consistency, 3),
            pace_topology_pattern=pattern,
        )
        
        return result.__dict__

    def _calculate_early_speed_score(self, history: List[Dict[str, Any]]) -> float:
        """초반 스피드 점수 계산: 초반 순위의 역수 정규화"""
        s1f_ords = [
            r["s1f_ord"] 
            for r in history 
            if r.get("s1f_ord") is not None
        ]
        
        if not s1f_ords:
            return self._NEUTRAL_SCORE
            
        avg_s1f_ord = float(np.mean(s1f_ords))
        return max(self._MIN_SCORE, 1.0 - (avg_s1f_ord / self._MAX_RANK_NORM))

    def _calculate_final_sprint_score(self, history: List[Dict[str, Any]]) -> float:
        """막판 스프린트 점수 계산: 초반 대비 최종 순위 상승폭 기반"""
        rank_gains = []
        for race in history:
            s1_rank = race.get("s1f_ord")
            final_rank = race.get("ord")
            if s1_rank and final_rank:
                rank_gains.append(s1_rank - final_rank)
        
        if not rank_gains:
            return self._NEUTRAL_SCORE
            
        avg_gain = float(np.mean(rank_gains))
        raw_score = self._NEUTRAL_SCORE + (avg_gain / self._RANK_GAIN_SCALE)
        return min(1.0, max(self._MIN_SCORE, raw_score))

    def _calculate_pace_consistency(self, history: List[Dict[str, Any]]) -> float:
        """페이스 일관성 점수: 과거 순위 변동 표준편차의 역수"""
        ranks = [r.get("ord", self._DEFAULT_RANK) for r in history]
        
        if len(ranks) < 2:
            return self._NEUTRAL_SCORE
            
        rank_volatility = float(np.std(ranks))
        return max(self._MIN_SCORE, 1.0 - (rank_volatility / self._CONSISTENCY_SCALE))

    def _classify_pace_pattern(self, early_speed: float, final_sprint: float) -> str:
        """페이스 패턴 분류"""
        if early_speed > self._PATTERN_THRESHOLD:
            return "front_runner"
        if final_sprint > self._PATTERN_THRESHOLD:
            return "closer"
        if early_speed < 0.3:
            return "slow_starter"
        return "balanced"

    def _create_neutral_result(self) -> PaceTopologyResult:
        """기본 중립값 결과 생성"""
        return PaceTopologyResult(
            early_speed_score=self._NEUTRAL_SCORE,
            mid_stamina_score=self._NEUTRAL_SCORE,
            final_sprint_score=self._NEUTRAL_SCORE,
            pace_consistency=self._NEUTRAL_SCORE,
            pace_topology_pattern="unknown",
        )
