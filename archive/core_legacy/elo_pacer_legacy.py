import logging
import math
from typing import Any, Dict, List

# 로깅 설정
logger = logging.getLogger(__name__)


class EloPacer:
    """
    체스/E-스포츠의 Elo 레이팅 개념을 경마(다인전)에 맞게 확장한 엔진입니다.
    출전한 마필들끼리 1:1 매치업 상태를 시뮬레이션하여
    "강한 상대를 이겼을 때는 보상을 크게, 약한 상대에게 졌을 때는
    페널티를 크게" 산출합니다.
    """

    def __init__(self, k_factor: float = 32.0, default_rating: float = 1500.0):
        """
        EloPacer 초기화

        Args:
            k_factor: 레이팅 변동 민감도 (기본값: 32.0)
            default_rating: 기본 레이팅 값 (기본값: 1500.0)
        """
        # K-Factor가 클수록 최근 경주 결과에 더 민감하게 반응(변동폭이 큼)
        if k_factor <= 0:
            raise ValueError("k_factor must be positive")
        if default_rating <= 0:
            raise ValueError("default_rating must be positive")

        self.k_factor = k_factor
        self.default_rating = default_rating
        logger.info(
            f"EloPacer initialized with k_factor={k_factor}, default_rating={default_rating}"
        )

    def expected_score(self, rating_a: float, rating_b: float) -> float:
        """
        레이팅 A가 레이팅 B를 이길 수학적 확률(기대 승점) 0.0 ~ 1.0

        Args:
            rating_a: 첫 번째 마필의 레이팅
            rating_b: 두 번째 마필의 레이팅

        Returns:
            float: 기대 승점 (0.0 ~ 1.0)

        Raises:
            ValueError: 레이팅 값이 유효하지 않은 경우
        """
        if rating_a <= 0 or rating_b <= 0:
            raise ValueError("Ratings must be positive")

        return 1.0 / (1.0 + math.pow(10, (rating_b - rating_a) / 400.0))

    def update_ratings_for_race(
        self, race_results: List[Dict[str, Any]]
    ) -> Dict[str, float]:
        """
        한 경주 결과를 입력받아 모든 출전 마필의 등락을 반영한
        '새로운 레이팅'을 리턴합니다.

        Args:
            race_results: 경주 결과 리스트
                [
                    {'hr_no': 'A_HORSE', 'rating': 1500.0, 'ord': 1},
                    {'hr_no': 'B_HORSE', 'rating': 1600.0, 'ord': 2}, ...
                ]

        Returns:
            Dict: 업데이트된 레이팅 딕셔너리 {'A_HORSE': 1512.4, 'B_HORSE': 1587.6}

        Raises:
            ValueError: 입력 데이터가 유효하지 않은 경우
        """
        if not race_results:
            logger.warning("Empty race results provided")
            return {}

        if not all("hr_no" in r and "ord" in r for r in race_results):
            logger.error("Invalid race results format: missing required fields")
            raise ValueError("Race results must contain 'hr_no' and 'ord' fields")

        n = len(race_results)
        if n < 2:
            logger.warning(
                f"Race has only {n} participant(s), returning original ratings"
            )
            return {
                r["hr_no"]: r.get("rating", self.default_rating) for r in race_results
            }

        new_ratings = {}
        try:
            # 초기 레이팅 설정
            new_ratings = {
                r["hr_no"]: float(r.get("rating", self.default_rating))
                for r in race_results
            }

            # 다인전 레이팅 등락이 비정상적으로 커지는 것을 막기 위해 (n-1)로 나누어 분산
            effective_k = self.k_factor / (n - 1)
            logger.debug(
                f"Calculating Elo updates with effective_k={effective_k} for {n} participants"
            )

            for i in range(n):
                horse_a = race_results[i]
                id_a = horse_a["hr_no"]
                rating_a = horse_a.get("rating", self.default_rating)
                ord_a = horse_a["ord"]

                total_delta = 0.0

                for j in range(n):
                    if i == j:
                        continue

                    horse_b = race_results[j]
                    rating_b = horse_b.get("rating", self.default_rating)
                    ord_b = horse_b["ord"]

                    # 1=승리, 0.5=동착, 0=패배
                    if ord_a < ord_b:
                        actual_score = 1.0
                    elif ord_a == ord_b:
                        actual_score = 0.5
                    else:
                        actual_score = 0.0

                    exp_score = self.expected_score(rating_a, rating_b)
                    delta = effective_k * (actual_score - exp_score)
                    total_delta += delta
                    logger.debug(
                        f"Elo update for {id_a}: expected={exp_score:.3f}, actual={actual_score}, delta={delta:.1f}"
                    )

                new_ratings[id_a] += total_delta
                logger.info(
                    f"Updated rating for {id_a}: {rating_a:.1f} -> {new_ratings[id_a]:.1f} (Δ={total_delta:.1f})"
                )

        except Exception as e:
            logger.error(f"Failed to update ratings: {e}")
            raise ValueError(f"Rating update failed: {e}") from e

        return new_ratings

    def calculate_race_difficulty(self, ratings: List[float]) -> float:
        """
        해당 경주에 출전한 마필들의 평균 레이팅 산출.
        대상 경주처럼 평균이 1800인 경주와 하위군 1300인 경주의 Z-Score를
        상대적으로 스케일링할 때 (시차 보정) 활용됩니다.

        Args:
            ratings: 마필 레이팅 리스트

        Returns:
            float: 평균 레이팅

        Raises:
            ValueError: 입력 데이터가 유효하지 않은 경우
        """
        if not ratings:
            logger.warning("Empty ratings list provided, returning default rating")
            return self.default_rating

        if any(r <= 0 for r in ratings):
            logger.error("Invalid rating values detected")
            raise ValueError("All ratings must be positive")

        average = sum(ratings) / len(ratings)
        logger.debug(
            f"Calculated race difficulty: {average:.1f} (from {len(ratings)} ratings)"
        )
        return average
