"""
Scheduler: 자산 배분 스케줄러 모듈
"""

import logging
from typing import Any, Dict, List, cast

from core import config

logger = logging.getLogger(__name__)


class Scheduler:
    """자산 배분 스케줄러"""

    def allocate_funds(
        self,
        ri_info: Dict[str, Any],
        track_config: Dict[str, Any],
        total_budget: int = 100000,
    ) -> List[Dict[str, Any]]:
        """RI Level을 기반으로 SLOT 1~5까지의 자본 분배율을 연산합니다."""
        # 유효성 검사
        if total_budget <= 0:
            logger.warning(f"Invalid total budget: {total_budget}")
            return [{"slot": i + 1, "amount": 0, "ratio": 0.0} for i in range(5)]

        # RI Level을 가져오되, 없을 경우 기본값 "S2"를 사용합니다.
        level = ri_info.get("level", "S2")

        # RI Level에 따라 자산 배분 전략을 결정합니다.
        # "S4" 레벨은 '관망/패스' 상태로 간주하여 투자 금액을 0으로 설정합니다.
        if level == "S4":
            ratios = [0.0, 0.0, 0.0, 0.0, 0.0]
        else:
            # S1, S2, S3 레벨에 따른 핵심 전략 키를 결정합니다.
            # "S1" 또는 "S3" 레벨이 아니면 기본적으로 "S2" 전략을 사용합니다.
            strategy_key = "S2"
            if level == "S1":
                strategy_key = "S1"
            elif level == "S3":
                strategy_key = "S3"
            # 만약 level이 "S2"이거나 다른 값(예: "S5")이면 strategy_key는 "S2"로 유지됩니다.

            # 자산 배분 전략 딕셔너리를 가져옵니다.
            # 먼저 track_config에서 'slot_strategy'를 찾고, 없으면 config.SLOT_STRATEGY를 사용합니다.
            slot_strategy = track_config.get("slot_strategy", {})
            if not slot_strategy:
                # config에 SLOT_STRATEGY가 없을 경우를 대비하여 getattr의 기본값으로 빈 딕셔너리({})를 사용합니다.
                # 이 값은 List[float] 타입으로 캐스팅됩니다.
                slot_strategy = cast(
                    Dict[str, List[float]], getattr(config, "SLOT_STRATEGY", {})
                )

            # 최종적으로 사용할 ratio 리스트를 결정합니다.
            # 1. 먼저 결정된 strategy_key에 해당하는 ratio를 찾습니다.
            # 2. 해당 strategy_key가 없으면 "S2" 전략의 ratio를 찾습니다.
            # 3. "S2" 전략도 없으면 기본값(default_ratios)을 사용합니다.
            default_ratios = [0.25, 0.25, 0.20, 0.20, 0.10]
            ratios = slot_strategy.get(
                strategy_key, slot_strategy.get("S2", default_ratios)
            )

        # 계산된 ratio에 따라 각 슬롯에 할당될 실제 자금(amount)을 계산합니다.
        slots = []
        for i, ratio in enumerate(ratios):
            # 예산(total_budget)에 ratio를 곱한 후 정수형으로 변환합니다.
            # 이 과정에서 부동소수점 연산으로 인한 미세한 오차가 발생할 수 있으며,
            # 총 예산이 슬롯별 금액의 합과 정확히 일치하지 않을 수 있습니다.
            funds = int(total_budget * ratio)
            slots.append({"slot": i + 1, "amount": funds, "ratio": ratio})

        return slots
