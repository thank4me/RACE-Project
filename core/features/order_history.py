"""
Order History Extractor: 경주 기록 분석 모듈
"""

from typing import Any, Dict, List, Final

import numpy as np


class OrderHistoryExtractor:
    """경주 기록 분석기
    
    경주 기록 데이터를 기반으로 다양한 성능 지표와 분석 결과를 계산하는 클래스.
    모든 계산 메서드는 0~1 범위의 정규화된 점수를 반환합니다.
    """

    # 상수 정의 (매직 넘버 제거)
    DEFAULT_REST_DAYS: Final[int] = 14
    MAX_REST_DAYS_THRESHOLD: Final[float] = 30.0
    DEFAULT_ELO_RATING: Final[float] = 1500.0
    DEFAULT_SCORE: Final[float] = 0.5
    MIN_SCORE: Final[float] = 0.1
    DECIMAL_PRECISION: Final[int] = 3
    Z_SCORE_SCALE_FACTOR: Final[float] = 3.0
    PHYSICAL_RATIO_BASE: Final[float] = 5.0

    def __init__(self, base_extractor: Any) -> None:
        self.base_extractor = base_extractor

    def compute_rest_performance(self, history: List[Dict[str, Any]]) -> float:
        """휴식 기간 기반 성능 점수 계산
        
        Args:
            history: 경주 기록 목록
            
        Returns:
            0.1 ~ 1.0 범위의 휴식 성능 점수.
            휴식 기간이 짧을수록 높은 점수를 반환합니다.
        """
        if not history:
            return self.DEFAULT_SCORE

        rest_days = [race.get("rest_days", self.DEFAULT_REST_DAYS) for race in history]
        average_rest_days = np.mean(rest_days)

        performance_score = max(
            self.MIN_SCORE,
            1.0 - (float(average_rest_days) / self.MAX_REST_DAYS_THRESHOLD)
        )
        
        return round(float(performance_score), self.DECIMAL_PRECISION)

    def calculate_dynamic_tier(self, history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """경주 기록 기반 동적 티어 계산
        
        Args:
            history: 경주 기록 목록
            
        Returns:
            티어 등급 (1~3)과 정규화된 점수를 포함하는 딕셔너리
        """
        if not history:
            return {"tier": 3, "score": self.DEFAULT_SCORE}

        average_rank = np.mean([race.get("rank", 10) for race in history])
        
        if average_rank <= 3:
            tier = 1
        elif average_rank <= 6:
            tier = 2
        else:
            tier = 3

        score = max(self.MIN_SCORE, 1.0 - (average_rank / 10.0))
        
        return {
            "tier": tier,
            "score": round(score, self.DECIMAL_PRECISION)
        }

    def _add_order_features(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """순서 관련 피처 추가 (향후 구현 예정)"""
        # TODO: 실제 피처 계산 로직 구현
        return {
            "order_feature_1": self.DEFAULT_SCORE,
            "order_feature_2": self.DEFAULT_SCORE,
        }

    def calculate_performance_acceleration(self, hr_no: str, race_date: str) -> float:
        """성능 가속도 계산 (향후 구현 예정)"""
        # TODO: 시간에 따른 성능 변화율 계산 로직 구현
        return self.DEFAULT_SCORE

    def calculate_competitiveness_index(
        self, all_entries: List[Dict[str, Any]], race_data: Dict[str, Any]
    ) -> float:
        """경쟁력 지수 계산
        
        출전마 전체의 ELO 레이팅 분포에서 현재 마의 상대적 위치를 정규화된 점수로 반환합니다.
        Z-score를 ±3σ 범위 내에서 0~1 값으로 매핑합니다.
        
        Args:
            all_entries: 해당 경주 출전마 전체 목록
            race_data: 대상 마의 경주 데이터
            
        Returns:
            0.0 ~ 1.0 범위의 경쟁력 지수
        """
        if not all_entries:
            return self.DEFAULT_SCORE
            
        ratings = [entry.get("elo_rating", self.DEFAULT_ELO_RATING) for entry in all_entries]
        current_rating = race_data.get("elo_rating", self.DEFAULT_ELO_RATING)
        
        average_rating = np.mean(ratings)
        rating_standard_deviation = np.std(ratings)
        
        if rating_standard_deviation == 0:
            return self.DEFAULT_SCORE
            
        z_score = (current_rating - average_rating) / rating_standard_deviation
        
        # Z-score를 0~1 범위로 정규화 (±3σ 범위가 99.7% 데이터를 포함)
        normalized_index = 0.5 + (z_score / self.Z_SCORE_SCALE_FACTOR)
        competitiveness_index = np.clip(normalized_index, 0.0, 1.0)
        
        return round(float(competitiveness_index), self.DECIMAL_PRECISION)

    def calculate_physical_score(
        self, hr_no: str, weight: float, payload: float, race_date: str
    ) -> float:
        """신체 효율 점수 계산
        
        마체중 대비 부담중량 비율을 기반으로 신체 부담도를 점수화합니다.
        부담중량 비율이 낮을수록 높은 점수를 반환합니다.
        
        Args:
            hr_no: 마 번호
            weight: 마 체중 (kg)
            payload: 부담중량 (kg)
            race_date: 경주 일자
            
        Returns:
            0.0 ~ 1.0 범위의 신체 효율 점수
        """
        if weight <= 0:
            return self.DEFAULT_SCORE
            
        weight_payload_ratio = payload / weight
        
        # 0.1 비율일 때 0.5점, 0일 때 1.0점, 0.2일 때 0점으로 스케일링
        normalized_score = 1.0 - (weight_payload_ratio * self.PHYSICAL_RATIO_BASE)
        physical_score = np.clip(normalized_score, 0.0, 1.0)
        
        return round(float(physical_score), self.DECIMAL_PRECISION)
