"""
Feature Extraction Utility Functions
피처 추출 헬퍼 메서드 모음
"""

from typing import Any, Dict, List

import numpy as np


def calculate_stability_score(recent_ranks: List[int]) -> float:
    """
    안정성 점수를 계산하는 헬퍼 메서드

    Args:
        recent_ranks: 최근 경주 순위 리스트

    Returns:
        안정성 점수 (0.0-1.0)
    """
    if not recent_ranks or len(recent_ranks) < 2:
        return 0.5

    rank_std = np.std(recent_ranks)
    normalized_std = min(1.0, rank_std / 5.0)
    stability_score = 1.0 - normalized_std
    return round(stability_score, 3)


def calculate_competition_intensity(all_entries: List[Dict[str, Any]]) -> float:
    """
    경쟁 강도를 계산하는 헬퍼 메서드

    Args:
        all_entries: 모든 출전마 정보 리스트

    Returns:
        경쟁 강도 (0.0-1.0)
    """
    competitor_recent_avg_ranks = []
    for entry in all_entries:
        recent_3 = entry.get("recent_3_races", [0, 0, 0])
        if recent_3 and len(recent_3) > 0:
            avg_rank = sum(recent_3) / len(recent_3)
            competitor_recent_avg_ranks.append(avg_rank)
        else:
            competitor_recent_avg_ranks.append(10.0)

    leading_contenders = sum(1 for rank in competitor_recent_avg_ranks if rank <= 3.0)

    total_competitors = len(all_entries)
    if total_competitors > 0:
        competition_intensity = min(1.0, leading_contenders / total_competitors)
    else:
        competition_intensity = 0.5
    return round(competition_intensity, 3)


def calculate_gate_position_score(
    gate_position: int, recent_positions: List[int]
) -> float:
    """
    게이트 위치 점수를 계산하는 헬퍼 메서드

    Args:
        gate_position: 게이트 위치
        recent_positions: 최근 경주 위치 리스트

    Returns:
        게이트 위치 점수 (0.0-1.0)
    """
    if gate_position > 0:
        gate_advantage = max(0.0, 1.0 - (gate_position - 1) * 0.1)
    else:
        gate_advantage = 0.5

    if len(recent_positions) >= 2:
        position_std = np.std(recent_positions)
        normalized_position_std = min(1.0, position_std / 5.0)
        position_stability = 1.0 - normalized_position_std
    else:
        position_stability = 0.5

    gate_position_score = gate_advantage * 0.6 + position_stability * 0.4
    return round(gate_position_score, 3)
