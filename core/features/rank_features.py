"""
Rank Feature Extractor: 순위 특징 추출 모듈
"""

from typing import Any, Dict


class RankFeatureExtractor:
    """순위 특징 추출기"""

    @staticmethod
    def extract_rank_features(data: Dict[str, Any]) -> Dict[str, Any]:
        """순위 특징 추출"""
        features = {
            "weight_rank": data.get("weight_rank", 0),
            "payload_rank": data.get("payload_rank", 0),
            "elo_rank": data.get("elo_rank", 0),
            "latent_ability_rank": data.get("latent_ability_rank", 0),
            "uncertainty_rank": data.get("uncertainty_rank", 0),
        }
        return features
