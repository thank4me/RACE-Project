"""
Base Feature Extractor: 기본 특징 추출 모듈
"""

from typing import Any, Dict


class BaseFeatureExtractor:
    """기본 특징 추출기"""

    def __init__(self, db_helper: Any) -> None:
        self.db_helper = db_helper

    @staticmethod
    def extract_base_features(data: Dict[str, Any]) -> Dict[str, Any]:
        """기본 특징 추출"""
        features = {
            "weight": data.get("weight", 0.0),
            "payload": data.get("payload", 0.0),
            "elo_rating": data.get("elo_rating", 1500.0),
            "latent_ability": data.get("latent_ability", 0.0),
            "uncertainty": data.get("uncertainty", 1.0),
        }
        return features

    def scale_features(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """
        [v27.0] 추출된 피처들을 모델 학습에 적합한 범위로 스케일링합니다.
        현재는 런타임 안정성을 위해 원본 피처를 그대로 반환합니다.
        """
        # TODO: 로컬 통계 기반 Min-Max Scaling 또는 z-score 정규화 로직 추가 예정
        return features

    def get_historical_results(self, hr_no: str, target_date: str) -> list[dict[str, Any]]:
        """
        마필의 과거 경주 결과를 데이터베이스에서 조회
        캡슐화 레이어: 외부 모듈은 db_helper 내부 구조를 알 필요가 없습니다.
        """
        return self.db_helper.get_historical_results(hr_no, target_date)
