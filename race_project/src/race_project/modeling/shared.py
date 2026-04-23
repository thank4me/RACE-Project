"""
모델링 모듈 공유 상수 및 유틸리티
중복 제거 및 일관성 유지를 위한 공통 정의
"""
from typing import List

# -----------------------------------------------------------------------------
# 공유 모델 피처 목록 (단일 소스 오브 트루스)
# -----------------------------------------------------------------------------
MODEL_FEATURES: List[str] = [
    "elo_rating", "latent_ability", "uncertainty",
    "early_speed_score", "mid_stamina_score", "final_sprint_score",
    "elo_uncertainty_interaction", "payload_weight_interaction", "pace_congestion_index",
    "competitiveness_index", "physical_score", "synergy_effect_score",
    "wgHr", "wgBudam", "rcDist", "gate_position_advantage",
    "spring_season", "summer_season", "autumn_season", "winter_season",
    "derby_season_weight", "monthly_intensity", "season_elo_volatility",
    "chul_no",
    "weight",
    "win_odds",
    "plc_odds",
    "pace_consistency", "rank_stability", "leading_contenders_count", 
    "position_gain_index", "g1f_relative_rank", "pass_ability", 
    "closer_potential_score", "synergy_intensity", "track_affinity", 
    "distance_specialization", "rest_recovery_effect", "condition_adaptability", 
    "performance_acceleration", "pace_topology_pattern", "stamina_decay_factor", 
    "elo_synergy_interaction", "physical_synergy_interaction",
    "rust_optimized_feature_1",
    "rust_optimized_feature_2"
]

REQUIRED_META_COLUMNS: List[str] = ["rcDate", "meet", "rcNo"]
DEFAULT_SPLIT_RATIOS = (0.70, 0.85)