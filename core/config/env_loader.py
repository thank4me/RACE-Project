"""
Env Loader: 환경 변수 로더 모듈
"""

import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class EnvLoader:
    """환경 변수 로더"""

    @staticmethod
    def load_from_env(
        name: str,
        env_json_var: str,
        default: Any,
        required_keys: Optional[List[str]] = None,
        sub_required_keys: Optional[List[str]] = None,
        list_item_type: Optional[Any] = None,
        numeric_keys: Optional[List[str]] = None,
    ) -> Optional[Any]:
        """환경 변수에서 JSON 기반 설정 로드"""
        env_json_val = os.environ.get(env_json_var)
        if not env_json_val:
            return None

        try:
            data = json.loads(env_json_val)
            return EnvLoader._validate(
                name,
                f"env {env_json_var}",
                data,
                default,
                required_keys,
                sub_required_keys,
                list_item_type,
                numeric_keys,
            )
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing failed for {env_json_var} ({name}): {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error parsing {env_json_var} ({name}): {e}")
            return None

    @staticmethod
    def _validate(
        name: str,
        source: str,
        data: Any,
        default: Any,
        required_keys: Optional[List[str]] = None,
        sub_required_keys: Optional[List[str]] = None,
        list_item_type: Optional[Any] = None,
        numeric_keys: Optional[List[str]] = None,
    ) -> Any:
        """데이터 유효성 검사"""
        if isinstance(default, dict):
            if not isinstance(data, dict):
                logger.error(f"Config '{name}' from {source} expected dict")
                return default
            return EnvLoader._validate_dict(
                name,
                source,
                data,
                default,
                required_keys,
                sub_required_keys,
                numeric_keys,
            )

        if isinstance(default, (int, float)) and not isinstance(default, bool):
            return EnvLoader._validate_numeric(name, source, data, default)

        if isinstance(default, list):
            return EnvLoader._validate_list(name, source, data, default, list_item_type)

        return data

    @staticmethod
    def _validate_dict(
        name: str,
        source: str,
        data: Dict[str, Any],
        default: Any,
        required_keys: Optional[List[str]] = None,
        sub_required_keys: Optional[List[str]] = None,
        numeric_keys: Optional[List[str]] = None,
    ) -> Any:
        """딕셔너리 내부 키 및 타입 검증"""
        if required_keys:
            missing = [k for k in required_keys if k not in data]
            if missing:
                logger.error(f"Config '{name}' from {source} missing keys: {missing}")
                return default

        if sub_required_keys:
            for pk, sv in data.items():
                if isinstance(sv, dict):
                    missing_sub = [k for k in sub_required_keys if k not in sv]
                    if missing_sub:
                        logger.error(
                            f"Config '{name}' from {source} child '{pk}' "
                            f"missing sub-keys: {missing_sub}"
                        )
                        return default

        if numeric_keys:
            for nk in numeric_keys:
                if nk in data and not isinstance(data[nk], (int, float)):
                    logger.error(
                        f"Config '{name}' from {source} key '{nk}' "
                        f"expected number but got {type(data[nk]).__name__}"
                    )
                    return default
        return data

    @staticmethod
    def _validate_numeric(name: str, source: str, data: Any, default: Any) -> Any:
        """수치형 범위 및 타입 검증"""
        if isinstance(default, float):
            if not isinstance(data, (float, int)) or not (0.0 <= float(data) <= 1.0):
                logger.error(
                    f"Config '{name}' from {source} must be 0.0-1.0 (got {data})"
                )
                return default
            return float(data)

        if isinstance(default, int) and not isinstance(default, bool):
            if not isinstance(data, int) or data <= 0:
                logger.error(
                    f"Config '{name}' from {source} must be positive int (got {data})"
                )
                return default
        return data

    @staticmethod
    def _validate_list(
        name: str, source: str, data: Any, default: Any, list_item_type: Optional[Any]
    ) -> Any:
        """리스트 유효성 검사"""
        if not isinstance(data, list) or len(data) == 0:
            logger.error(f"Config '{name}' from {source} must be non-empty list")
            return default

        if list_item_type and not all(
            isinstance(item, list_item_type) for item in data
        ):
            invalid_types = {
                type(item).__name__
                for item in data
                if not isinstance(item, list_item_type)
            }
            logger.error(
                f"Config '{name}' in {source} must be {list_item_type.__name__} "
                f"(got: {invalid_types})"
            )
            return default
        return data
