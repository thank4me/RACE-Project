from typing import Optional

import numpy as np
from numpy.typing import NDArray


class HorseKalmanFilter:
    """[v22.10] Hybrid Kalman Filter - Vectorized for Mojo Acceleration.
    마필의 진짜 실력(Latent Ability)과 불확실성(Uncertainty)을 추적합니다.
    SIMD 연산 및 병렬 처리가 가능하도록 벡터화된 인터페이스를 제공합니다.
    """

    def __init__(self, base_q: float = 0.05, base_r: float = 1.0) -> None:
        self.base_q = base_q
        self.base_r = base_r

    def update(
        self,
        prior_ability: float,
        prior_uncertainty: float,
        measured_performance: float,
        is_after_long_rest: bool = False,
        has_jockey_changed: bool = False,
    ) -> dict[str, float]:
        """단일 마필 업데이트 (기존 호환성 유지)"""
        if prior_uncertainty < 0:
            raise ValueError("prior_uncertainty must be non-negative")

        p_ability = np.array([prior_ability], dtype=np.float64)
        p_uncertainty = np.array([prior_uncertainty], dtype=np.float64)
        measurement = np.array([measured_performance], dtype=np.float64)

        q_boost = 0.0
        r_boost = 0.0
        if is_after_long_rest:
            q_boost += 0.5
            r_boost += 2.0  # 휴양 복귀 시 측정치에 대한 신뢰도 저하 (Kalman Gain 감소)
        if has_jockey_changed:
            q_boost += 0.1

        res_a, res_u = self.update_vectorized(
            p_ability,
            p_uncertainty,
            measurement,
            np.array([q_boost]),
            np.array([r_boost]),
        )
        return {"latent_ability": float(res_a[0]), "uncertainty": float(res_u[0])}

    def update_vectorized(
        self,
        prior_abilities: NDArray[np.float64],
        prior_uncertainties: NDArray[np.float64],
        measurements: NDArray[np.float64],
        q_boosts: NDArray[np.float64],
        r_boosts: Optional[NDArray[np.float64]] = None,
    ) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        """
        [Mojo-Ready] 대량의 마필 상태를 한 번에 업데이트합니다.
        Mojo의 SIMD/Parallelize 구문으로 이식하기 최적화된 구조입니다.

        Args:
            prior_abilities: (N,) shape의 이전 실력 배열
            prior_uncertainties: (N,) shape의 이전 불확실성 배열
            measurements: (N,) shape의 측정된 퍼포먼스 배열
            q_boosts: (N,) shape의 노이즈 가중치 배열
            r_boosts: (N,) shape의 측정 노이즈 가중치 추가 배열

        Returns:
            (new_abilities, new_uncertainties) 튜플
        """
        if r_boosts is None:
            r_boosts = np.zeros_like(q_boosts)

        # 1. Prediction Step (P_pred = P_prior + Q)
        dynamic_q = self.base_q + q_boosts
        p_predicted = prior_uncertainties + dynamic_q

        # 2. Kalman Gain (K = P_pred / (P_pred + R))
        dynamic_r = self.base_r + r_boosts
        kalman_gain = p_predicted / (p_predicted + dynamic_r)

        # 3. Update Step
        # x_new = x_prior + K * (z - x_prior)
        new_abilities = prior_abilities + kalman_gain * (measurements - prior_abilities)

        # P_new = (1 - K) * P_pred
        new_uncertainties = (1.0 - kalman_gain) * p_predicted

        return new_abilities, new_uncertainties

    def predict_expected_performance(self, current_ability: float) -> float:
        return current_ability
