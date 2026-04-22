import abc
import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.isotonic import IsotonicRegression


# Module Constants
DEFAULT_MISSING_TIME_VALUE: float = 1.0
MINIMUM_STD_DEVIATION: float = 1e-6
DEFAULT_PACE_WEIGHT_FACTOR: float = 0.5
BASE_PACE_MULTIPLIER: float = 1.0


@dataclass(frozen=True)
class RaceGroupData:
    """Immutable race group data container with type safety."""
    rc_no: str
    race_date: str
    track_code: str
    distance: int
    pace_rating: float
    entries: Tuple[Dict[str, Any], ...]
    recency_weight: float = 1.0


class GroupNormalizer:
    """
    Normalizes horse features within a race group using weighted Z-Score.
    Applies pace-based weighting to give higher confidence to faster race results.

    This class is stateless, thread-safe and produces no side effects.
    """

    __slots__ = ("pace_weight_factor",)

    def __init__(self, pace_weight_factor: float = DEFAULT_PACE_WEIGHT_FACTOR) -> None:
        if pace_weight_factor < 0.0:
            raise ValueError(f"Pace weight factor cannot be negative: {pace_weight_factor}")
        self.pace_weight_factor = pace_weight_factor

    def normalize(self, group: RaceGroupData) -> List[Dict[str, Any]]:
        """
        Returns new list of entries with normalized scores applied.
        Does NOT mutate input group or entries (pure function).
        """
        if not group.entries:
            return []

        pace_multiplier = self._calculate_pace_multiplier(group.pace_rating)
        times_array = self._extract_valid_times(group.entries)
        mean_time, std_time = self._calculate_statistics(times_array)

        normalized_entries = []
        for entry, time in zip(group.entries, times_array):
            weighted_score = self._calculate_weighted_z_score(time, mean_time, std_time, pace_multiplier)
            new_entry = entry.copy()
            new_entry["pace_weighted_z_score"] = weighted_score
            normalized_entries.append(new_entry)

        return normalized_entries

    def _calculate_pace_multiplier(self, pace_rating: float) -> float:
        """Calculate dynamic multiplier based on race pace quality."""
        return BASE_PACE_MULTIPLIER + (pace_rating * self.pace_weight_factor)

    def _extract_valid_times(self, entries: Tuple[Dict[str, Any], ...]) -> np.ndarray:
        """Extract and sanitize standardized times from entries."""
        times = []
        for entry in entries:
            time_value = entry.get("standardized_time")
            times.append(float(time_value) if time_value is not None else DEFAULT_MISSING_TIME_VALUE)

        return np.array(times, dtype=np.float64)

    @staticmethod
    def _calculate_statistics(times_array: np.ndarray) -> Tuple[float, float]:
        """Calculate mean and safe standard deviation for time values."""
        mean_time = float(np.mean(times_array))
        std_time = float(np.std(times_array))

        # Prevent division by zero with numerical stability guard
        if math.isnan(std_time) or std_time <= MINIMUM_STD_DEVIATION:
            std_time = 1.0

        return mean_time, std_time

    @staticmethod
    def _calculate_weighted_z_score(time: float, mean: float, std: float, pace_multiplier: float) -> float:
        """Calculate pace-weighted Z-Score for a single entry."""
        z_score = (time - mean) / std
        return z_score * pace_multiplier


class BasePredictor(abc.ABC):
    """
    예측 모델들의 교체와 앙상블을 돕기 위한 전략 패턴 최상위 인터페이스.
    CatBoostPredictor, LGBMRankerPredictor 등이 이를 상속받아 구현합니다.
    """

    @abc.abstractmethod
    def fit(self, X_groups: List[RaceGroupData]) -> None:
        """주어진 경주 단위 데이터 배열로 모델을 학습시킵니다."""
        pass

    @abc.abstractmethod
    def predict(self, group: RaceGroupData) -> np.ndarray:
        """한 경주(Group)의 출전 마필 배열을 받아 점수나 순위 배열을 반환합니다."""
        pass

    @abc.abstractmethod
    def save_model(self, path: str) -> None:
        """모델 가중치를 디스크에 영속화합니다."""
        pass

    @abc.abstractmethod
    def load_model(self, path: str) -> None:
        """저장된 모델 가중치를 메모리로 불러옵니다."""
        pass

    def calibrate(self, scores: np.ndarray, true_probs: np.ndarray) -> np.ndarray:
        """
        Calibrate model output scores to proper probabilities using Isotonic Regression.
        Preserves monotonic ordering while matching empirical probability distribution.

        Args:
            scores: Raw model output scores
            true_probs: Observed empirical probabilities for calibration

        Returns:
            Calibrated probabilities in range [0, 1]
        """
        if len(scores) != len(true_probs):
            raise ValueError(f"Score and probability arrays must have same length: {len(scores)} vs {len(true_probs)}")

        if len(scores) < 2:
            raise ValueError(f"Calibration requires at least 2 samples, got {len(scores)}")

        try:
            iso_reg = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
            iso_reg.fit(scores.reshape(-1, 1), true_probs)
            result = iso_reg.transform(scores.reshape(-1, 1)).flatten()
            return np.asarray(result, dtype=np.float64)
        except (ValueError, np.linalg.LinAlgError) as e:
            raise RuntimeError(f"Score calibration failed: {str(e)}") from e
