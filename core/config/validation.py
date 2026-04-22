"""
Configuration Validation Module
설정 데이터 유효성 검사 로직 분리
"""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def deep_merge(base: Any, update: Any) -> Any:
    """[v18.0] 딕셔너리와 리스트를 재귀적으로 병합하여 설정 확장 지원"""
    if isinstance(base, dict) and isinstance(update, dict):
        for k, v in update.items():
            if k in base:
                base[k] = deep_merge(base[k], v)
            else:
                base[k] = v
        return base
    if isinstance(base, list) and isinstance(update, list):
        return list(set(base + update))  # 중복 제거된 리스트 병합
    return update


def validate_dict(
    name: str,
    source: str,
    data: Dict[str, Any],
    default: Any,
    required_keys: Optional[List[str]] = None,
    sub_required_keys: Optional[List[str]] = None,
    numeric_keys: Optional[List[str]] = None,
) -> Any:
    """딕셔너리 내부 키 및 타입 검증"""
    # 필수 키 존재 여부 확인
    if required_keys:
        missing = [k for k in required_keys if k not in data]
        if missing:
            logging.error(f"Config '{name}' from {source} missing keys: {missing}")
            return default

    # 하위 필수 키 확인
    if sub_required_keys:
        for pk, sv in data.items():
            if isinstance(sv, dict):
                missing_sub = [k for k in sub_required_keys if k not in sv]
                if missing_sub:
                    logging.error(
                        f"Config '{name}' from {source} child '{pk}' "
                        f"missing sub-keys: {missing_sub}"
                    )
                    return default

    # 숫자 키 타입 검증
    if numeric_keys:
        for nk in numeric_keys:
            if nk in data and not isinstance(data[nk], (int, float)):
                logging.error(
                    f"Config '{name}' from {source} key '{nk}' "
                    f"expected number but got {type(data[nk]).__name__}"
                )
                return default
    return data


def validate_numeric(name: str, source: str, data: Any, default: Any) -> Any:
    """수치형 범위 및 타입 검증"""
    if isinstance(default, float):
        if not isinstance(data, (float, int)) or not (0.0 <= float(data) <= 1.0):
            logging.error(f"Config '{name}' from {source} must be 0.0-1.0 (got {data})")
            return default
        return float(data)

    if isinstance(default, int) and not isinstance(default, bool):
        if not isinstance(data, int) or data <= 0:
            logging.error(
                f"Config '{name}' from {source} must be positive int (got {data})"
            )
            return default
    return data


def validate_list(
    name: str, source: str, data: Any, default: Any, list_item_type: Optional[Any]
) -> Any:
    """리스트 유효성 검사"""
    if not isinstance(data, list) or len(data) == 0:
        logging.error(f"Config '{name}' from {source} must be non-empty list")
        return default

    if list_item_type and not all(isinstance(item, list_item_type) for item in data):
        invalid_types = {
            type(item).__name__ for item in data if not isinstance(item, list_item_type)
        }
        logging.error(
            f"Config '{name}' in {source} must be {list_item_type.__name__} "
            f"(got: {invalid_types})"
        )
        return default
    return data


def validate(
    name: str,
    source: str,
    data: Any,
    default: Any,
    required_keys: Optional[List[str]] = None,
    sub_required_keys: Optional[List[str]] = None,
    list_item_type: Optional[Any] = None,
    numeric_keys: Optional[List[str]] = None,
) -> Any:
    """[v9.5.11] 데이터 유효성 검사 메인 로직"""
    if isinstance(default, dict):
        if not isinstance(data, dict):
            logging.error(f"Config '{name}' from {source} expected dict")
            return default
        return validate_dict(
            name,
            source,
            data,
            default,
            required_keys,
            sub_required_keys,
            numeric_keys,
        )

    if isinstance(default, (int, float)) and not isinstance(default, bool):
        return validate_numeric(name, source, data, default)

    if isinstance(default, list):
        return validate_list(name, source, data, default, list_item_type)

    return data
