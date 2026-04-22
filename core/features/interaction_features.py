"""
Interaction Feature Extractor: 상호작용 특징 추출 모듈
"""

from typing import Any, Dict


class InteractionFeatureExtractor:
    """상호작용 특징 추출기"""

    @staticmethod
    def extract_interaction_features(data: Dict[str, Any]) -> Dict[str, Any]:
        """상호작용 특징 추출"""
        features = {
            "elo_uncertainty_interaction": data.get("elo_rating", 1500.0)
            * data.get("uncertainty", 1.0),
            "payload_weight_interaction": data.get("payload", 0.0)
            * data.get("weight", 0.0),
        }
        return features
