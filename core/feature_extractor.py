import logging
from typing import Any, Dict, List, Final

from .features.base_extractor import BaseFeatureExtractor
from .features.closer_analysis import CloserAnalysisExtractor
from .features.order_history import OrderHistoryExtractor
from .features.pace_topology import PaceTopologyExtractor
from .features.synergy_affinity import SynergyAffinityExtractor
from .features.utils import (
    calculate_competition_intensity,
    calculate_gate_position_score,
    calculate_stability_score,
)

logger = logging.getLogger(__name__)

# Constants for default values (type-checked, searchable, single source of truth)
DEFAULT_ELO_RATING: Final[float] = 1500.0
DEFAULT_LATENT_ABILITY: Final[float] = 100.0
DEFAULT_UNCERTAINTY: Final[float] = 10.0
DEFAULT_HORSE_WEIGHT: Final[float] = 500.0
DEFAULT_PAYLOAD: Final[float] = 55.0


class KRAFeatureExtractor:
    """
    [Phase 3] 마필 및 경주 환경의 특성을 정렬 분석하여
    머신러닝 모델을 위한 파생 변수(Features)를 추출하는 지능화 모듈.
    (Facade Pattern: 하위 모듈로 역할 위임)
    """

    def __init__(self, db_helper: Any) -> None:
        self.base = BaseFeatureExtractor(db_helper)
        self.pace = PaceTopologyExtractor(self.base)
        self.closer = CloserAnalysisExtractor(self.base)
        self.synergy = SynergyAffinityExtractor(self.base)
        self.order = OrderHistoryExtractor(self.base)

    def get_historical_results(
        self, hr_no: str, target_date: str
    ) -> List[Dict[str, Any]]:
        """마필의 과거 경주 결과를 데이터베이스에서 조회"""
        return self.base.get_historical_results(hr_no, target_date)

    def build_race_features(
        self, hr_no: str, jk_no: str, tr_no: str, target_date: str
    ) -> Dict[str, Any]:
        """해당 마필에 대한 통합 파생 변수 생성 (최적화 버전)"""
        history = self.get_historical_results(hr_no, target_date)

        synergy = self.synergy.compute_synergy(history, jk_no, tr_no)
        rest_perf = self.order.compute_rest_performance(history)
        tier_info = self.order.calculate_dynamic_tier(history)
        hist_pz = self.pace.compute_historical_pace_z(history)

        basic_features = {
            "jk_synergy": synergy["jk_synergy"],
            "tr_synergy": synergy["tr_synergy"],
            "rest_performance_idx": rest_perf,
            "dynamic_tier": tier_info["tier"],
            "dynamic_score": tier_info["score"],
            "hist_pace_z": hist_pz,
        }

        # 순서 예측 피처 추가
        order_features = self.order._add_order_features({"hr_no": hr_no})
        basic_features.update(order_features)

        return basic_features

    def build_advanced_features(
        self, all_entries: List[Dict[str, Any]], race_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """고급 피처 계산 (상호작용, 안정성 등 포함)"""
        hr_no = race_data["hr_no"]
        jk_no = race_data["jk_no"]
        tr_no = race_data["tr_no"]
        race_date = race_data["race_date"]
        track_code = race_data["track_code"]
        distance = race_data["distance"]
        moisture = race_data["moisture"]

        # Synergy 및 Order 관련 피처 계산
        track_affinity = self.synergy.calculate_track_affinity(
            hr_no, track_code, race_date
        )
        synergy_intensity = self.synergy.calculate_synergy_intensity(
            hr_no, jk_no, tr_no, race_date
        )
        distance_spec = self.synergy.calculate_distance_specialization(
            hr_no, distance, race_date
        )
        rest_effect = self.synergy.calculate_rest_recovery_effect(hr_no, race_date)
        cond_adapt = self.synergy.calculate_condition_adaptability(
            hr_no, moisture, race_date
        )
        perf_accel = self.order.calculate_performance_acceleration(hr_no, race_date)
        competitiveness = self.order.calculate_competitiveness_index(
            all_entries, race_data
        )

        # Physical 및 Synergy 효과 계산
        weight = race_data.get("weight", DEFAULT_HORSE_WEIGHT)
        payload = race_data.get("payload", DEFAULT_PAYLOAD)
        physical_score = self.order.calculate_physical_score(
            hr_no, weight, payload, race_date
        )

        jk_no_val = race_data.get("jk_no", "")
        tr_no_val = race_data.get("tr_no", "")
        synergy_effect_score = self.synergy.calculate_synergy_effect_score(
            hr_no, jk_no_val, tr_no_val, race_date
        )

        # Pace 및 Closer 분석
        pace_analysis = self.pace.analyze_pace_topology(hr_no, race_date)
        closer_analysis = self.closer.analyze_closer_potential(
            hr_no, race_date, all_entries
        )

        # 기본 피처 설정
        advanced_features = {
            "track_affinity": track_affinity,
            "synergy_intensity": synergy_intensity,
            "distance_specialization": distance_spec,
            "rest_recovery_effect": rest_effect,
            "condition_adaptability": cond_adapt,
            "performance_acceleration": perf_accel,
            "competitiveness_index": competitiveness,
            "physical_score": physical_score,
            "synergy_effect_score": synergy_effect_score,
            "early_speed_score": pace_analysis["early_speed_score"],
            "mid_stamina_score": pace_analysis["mid_stamina_score"],
            "final_sprint_score": pace_analysis["final_sprint_score"],
            "pace_consistency": pace_analysis["pace_consistency"],
            "pace_topology_pattern": pace_analysis["pace_topology_pattern"],
            "pace_congestion_index": closer_analysis["pace_congestion_index"],
            "g1f_relative_rank": closer_analysis["g1f_relative_rank"],
            "position_gain_index": closer_analysis["position_gain_index"],
            "stamina_decay_factor": closer_analysis["stamina_decay_factor"],
            "pass_ability": closer_analysis["pass_ability"],
            "closer_potential_score": closer_analysis["closer_potential_score"],
            "elo_rating": race_data.get("elo_rating", DEFAULT_ELO_RATING),
            "latent_ability": race_data.get("latent_ability", DEFAULT_LATENT_ABILITY),
            "uncertainty": race_data.get("uncertainty", DEFAULT_UNCERTAINTY),
        }

        # 상호작용 피처 계산
        elo_uncertainty_interaction = race_data.get("elo_rating", DEFAULT_ELO_RATING) / (
            1 + race_data.get("uncertainty", DEFAULT_UNCERTAINTY)
        )
        advanced_features["elo_uncertainty_interaction"] = elo_uncertainty_interaction

        payload_weight_interaction = (
            race_data.get("payload", DEFAULT_PAYLOAD) / race_data.get("weight", DEFAULT_HORSE_WEIGHT)
            if race_data.get("weight", DEFAULT_HORSE_WEIGHT) > 0
            else 0.1
        )
        advanced_features["payload_weight_interaction"] = payload_weight_interaction

        elo_synergy_interaction = race_data.get("elo_rating", DEFAULT_ELO_RATING) * (
            1 + race_data.get("ext_jk_synergy", 0) + race_data.get("ext_tr_synergy", 0)
        )
        advanced_features["elo_synergy_interaction"] = elo_synergy_interaction

        physical_synergy_interaction = race_data.get("physical_score", 0.5) * (
            1 + race_data.get("ext_jk_synergy", 0) + race_data.get("ext_tr_synergy", 0)
        )
        advanced_features["physical_synergy_interaction"] = physical_synergy_interaction

        # 안정성 및 경쟁 강도 계산
        recent_5_ranks = race_data.get("recent_3_races", [0, 0, 0]) + [0, 0]
        advanced_features["rank_stability"] = calculate_stability_score(recent_5_ranks)

        advanced_features["leading_contenders_count"] = calculate_competition_intensity(
            all_entries
        )

        # 게이트 위치 및 안정성 계산
        gate_position = race_data.get("gate_position", 0)
        recent_positions = race_data.get("recent_3_races", [0, 0, 0])
        advanced_features["gate_position_advantage"] = calculate_gate_position_score(
            gate_position, recent_positions
        )

        # 피처 스케일링
        scaled_advanced = self.base.scale_features(advanced_features)
        return scaled_advanced
