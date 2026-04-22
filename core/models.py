from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class ScoringContext:
    """Container for race-level context used across all scoring strategies.

    Attributes:
        track_code: Identifier for the race track (S/B/J).
        moisture: Current track moisture percentage.
        distance: Race distance in meters.
        all_horses: List of all horse data in the race for relative analysis.
        race_info: Metadata dictionary from the API.
        track_config: Detailed track-specific settings (injected via DI).
    """

    track_code: str
    moisture: float
    distance: int
    all_horses: List[Dict[str, Any]]
    race_info: Dict[str, Any]
    track_config: Dict[str, Any]

    def __post_init__(self) -> None:
        """Validate invariants after initialization."""
        self._validate_track_code()
        self._validate_moisture()
        self._validate_distance()
        self._validate_all_horses()
        self._validate_race_info()
        self._validate_track_config()

    def _validate_track_code(self) -> None:
        if not isinstance(self.track_code, str):
            raise ValueError("track_code must be a string")

    def _validate_moisture(self) -> None:
        if not isinstance(self.moisture, (int, float)):
            raise ValueError("moisture must be a number")
        if self.moisture < 0:
            raise ValueError(f"moisture cannot be negative: {self.moisture}")

    def _validate_distance(self) -> None:
        if not isinstance(self.distance, int):
            raise ValueError("distance must be an integer")
        if self.distance <= 0:
            raise ValueError(f"distance must be positive: {self.distance}")

    def _validate_all_horses(self) -> None:
        if not isinstance(self.all_horses, list):
            raise ValueError("all_horses must be a list")

    def _validate_race_info(self) -> None:
        if not isinstance(self.race_info, dict):
            raise ValueError("race_info must be a dictionary")

    def _validate_track_config(self) -> None:
        if not isinstance(self.track_config, dict):
            raise ValueError("track_config must be a dictionary")


@dataclass(frozen=True)
class FactorResult:
    """Atomic scoring result for a specific factor category.

    Attributes:
        category: The scoring category (e.g., 'physical_dynamic').
        scores: Dictionary of raw factor names and their float values.
    """

    category: str
    scores: Dict[str, float]

    def __post_init__(self) -> None:
        """Validate invariants after initialization."""
        self._validate_category()
        self._validate_scores_structure()

    def _validate_category(self) -> None:
        if not isinstance(self.category, str):
            raise ValueError("category must be a string")

    def _validate_scores_structure(self) -> None:
        if not isinstance(self.scores, dict):
            raise ValueError("scores must be a dictionary")
        
        for key, value in self.scores.items():
            if not isinstance(key, str):
                raise ValueError(f"Invalid score key type for '{key}': must be string")
            if not isinstance(value, (int, float)):
                raise ValueError(f"Invalid score value for '{key}': must be numeric")
