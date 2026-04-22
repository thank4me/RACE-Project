import re
from typing import Any, Optional, Tuple


def parse_horse_weight(weight_str: Optional[str]) -> Tuple[float, float]:
    """
    [Centralized] 마체중 문자열에서 현재 체중과 증감을 파싱합니다.
    예: "472(0)" -> (472.0, 0.0), "480(+5)" -> (480.0, 5.0)
    """
    if not weight_str:
        return 0.0, 0.0

    try:
        # 괄호와 증감이 포함된 형식: 472(+5)
        match = re.search(r"(\d+)\s*\(([\+\-]?\d+)\)", str(weight_str))
        if match:
            return float(match.group(1)), float(match.group(2))

        # 숫자만 있는 형식: 472
        digits_match = re.search(r"(\d+)", str(weight_str))
        if digits_match:
            return float(digits_match.group(1)), 0.0

        return 0.0, 0.0
    except Exception as e:
        raise ValueError(f"Failed to parse horse weight: {e}")


def parse_moisture(track_str: Optional[str]) -> float:
    """
    주로 상태 문자열에서 함수율(%)을 추출합니다.
    예: "건조 (2%)" -> 2.0, "포화(19%)" -> 19.0
    """
    if not track_str:
        return 0.0

    try:
        match = re.search(r"\((\d+)\s*%\)", str(track_str))
        if match:
            return float(match.group(1))
        return 0.0
    except Exception as e:
        raise ValueError(f"Failed to parse moisture: {e}")


def clean_float(val: Any, default: float = 0.0) -> float:
    """
    비정형 문자열을 안전하게 float으로 변환합니다. (-, None, 빈공백 처리)
    """
    if val is None or str(val).strip() in ["", "-", "None"]:
        return default
    try:
        # 괄호 등이 포함된 경우 숫지만 남기기 (체중 외의 일반 필드용)
        if isinstance(val, str) and "(" in val:
            val = val.split("(")[0]
        return float(val)
    except (ValueError, TypeError):
        return default
