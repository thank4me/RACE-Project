"""
모델링 모듈 공유 상수 및 유틸리티
중복 제거 및 일관성 유지를 위한 공통 정의
"""
from typing import List

# -----------------------------------------------------------------------------
# 공유 모델 피처 목록 (단일 소스 오브 트루스)
# -----------------------------------------------------------------------------
# [v8.2] 0-기여 특성 제거: latent_ability, uncertainty, synergy_effect_score,
# pace_congestion_index, leading_contenders_count, synergy_intensity, track_affinity,
# rest_recovery_effect, distance_specialization, condition_adaptability,
# performance_acceleration, stamina_decay_factor, pace_topology_pattern,
# rust_optimized_feature_1, rust_optimized_feature_2
MODEL_FEATURES: List[str] = [
    "elo_rating",
    "early_speed_score", "mid_stamina_score", "final_sprint_score",
    "elo_uncertainty_interaction", "payload_weight_interaction",
    "competitiveness_index", "physical_score",
    "wgHr", "wgBudam", "rcDist", "gate_position_advantage",
    "spring_season", "summer_season", "autumn_season", "winter_season",
    "derby_season_weight", "monthly_intensity", "season_elo_volatility",
    "chul_no",
    "weight",
    "win_odds",
    "plc_odds",
    "pace_consistency", "rank_stability",
    "position_gain_index", "g1f_relative_rank", "pass_ability",
    "closer_potential_score",
    "elo_synergy_interaction", "physical_synergy_interaction"
]

REQUIRED_META_COLUMNS: List[str] = ["rcDate", "meet", "rcNo"]
DEFAULT_SPLIT_RATIOS = (0.70, 0.85)