import re
from typing import Any, Optional, Tuple


# Precompile regex patterns once at module level (performance optimization)
_HORSE_WEIGHT_PATTERN = re.compile(r"(\d+)\s*\(([\+\-]?\d+)\)")
_DIGITS_ONLY_PATTERN = re.compile(r"(\d+)")
_MOISTURE_PATTERN = re.compile(r"\((\d+)\s*%\)")
_INVALID_FLOAT_VALUES = {"", "-", "None"}


def parse_horse_weight(weight_str: Optional[str]) -> Tuple[float, float]:
    """
    [Centralized] 마체중 문자열에서 현재 체중과 증감을 파싱합니다.
    예: "472(0)" -> (472.0, 0.0), "480(+5)" -> (480.0, 5.0)
    
    Returns:
        (current_weight, weight_change) tuple, defaults to (0.0, 0.0) for invalid input
    Raises:
        ValueError: If parsing fails for unexpected reasons
    """
    if not weight_str:
        return 0.0, 0.0

    input_str = str(weight_str)

    try:
        match = _HORSE_WEIGHT_PATTERN.search(input_str)
        if match:
            return float(match.group(1)), float(match.group(2))

        digits_match = _DIGITS_ONLY_PATTERN.search(input_str)
        if digits_match:
            return float(digits_match.group(1)), 0.0

        return 0.0, 0.0
    except Exception as e:
        raise ValueError(f"Failed to parse horse weight: {e}") from e


def parse_moisture(track_str: Optional[str]) -> float:
    """
    주로 상태 문자열에서 함수율(%)을 추출합니다.
    예: "건조 (2%)" -> 2.0, "포화(19%)" -> 19.0
    
    Returns:
        moisture percentage as float, defaults to 0.0 for invalid input
    Raises:
        ValueError: If parsing fails for unexpected reasons
    """
    if not track_str:
        return 0.0

    try:
        match = _MOISTURE_PATTERN.search(str(track_str))
        return float(match.group(1)) if match else 0.0
    except Exception as e:
        raise ValueError(f"Failed to parse moisture: {e}") from e


def clean_float(val: Any, default: float = 0.0) -> float:
    """
    비정형 문자열을 안전하게 float으로 변환합니다. (-, None, 빈공백 처리)
    
    Handles: None, empty strings, "-", "None", and values with parenthetical suffixes
    Returns:
        Parsed float value or default if parsing fails
    """
    if val is None:
        return default
    
    str_val = str(val).strip()
    if str_val in _INVALID_FLOAT_VALUES:
        return default

    try:
        if "(" in str_val:
            str_val = str_val.split("(")[0]
        return float(str_val)
    except (ValueError, TypeError):
        return default