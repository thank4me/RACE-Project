import copy
import json
import logging
import os
import sys
from typing import Any, Dict, List, Optional, cast

# 로깅 설정
logger = logging.getLogger(__name__)

import re
from pathlib import Path

from core.config.cache_manager import ConfigCacheManager
from core.config.validation import deep_merge, validate


def _check_module_loaded(module_name: str) -> bool:
    """모듈 로드 상태 확인"""
    return module_name in sys.modules


class ConfigLoader:
    """
    [v9.5.2] Universal Configuration Loader with Hot-Reload and TTL Support
    Standardizes the logic for loading configs from ENV JSON, External Files,
    or Defaults with enhanced security and validation.
    """

    # 캐시 관리자 인스턴스
    _cache_manager = ConfigCacheManager(max_cache_size=100, default_ttl=3600)

    @staticmethod
    def _sanitize_path(path: str) -> str:
        """설정 파일 경로 검증 및 sanitization"""
        # 절대 경로로 변환
        abs_path = os.path.abspath(path)

        # 프로젝트 루트 디렉토리 검증
        project_root = Path(__file__).resolve().parent.parent.parent
        if not str(abs_path).startswith(str(project_root)):
            raise ValueError(f"Config path must be within project root: {abs_path}")

        # 위험한 문자 제거 (경로 구분자 \ / 및 드라이브 기호 : 는 유지)
        sanitized = re.sub(r"[*?\"<>|]", "_", abs_path)
        return sanitized

    @staticmethod
    def _load_from_env(
        name: str,
        env_json_var: str,
        default: Any,
        required_keys: Optional[List[str]],
        sub_required_keys: Optional[List[str]],
        list_item_type: Optional[Any],
        numeric_keys: Optional[List[str]],
    ) -> Optional[Any]:
        """환경 변수에서 JSON 기반 설정 로드 (보안 강화)"""
        env_json_val = os.environ.get(env_json_var)
        if not env_json_val:
            return None

        try:
            # JSON 크기 제한 (1MB)
            if len(env_json_val) > 1024 * 1024:
                logger.error(f"Environment variable {env_json_var} too large (>1MB)")
                return None

            data = json.loads(env_json_val)
            return validate(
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
            logger.error(f"Error loading config from {env_json_var}: {e}")
            return None

    @staticmethod
    def load(
        name: str,
        default: Any,
        env_json_var: Optional[str] = None,
        env_path_var: Optional[str] = None,
        file_name: Optional[str] = None,
        required_keys: Optional[List[str]] = None,
        merge_defaults: bool = True,
        sub_required_keys: Optional[List[str]] = None,
        list_item_type: Optional[Any] = None,
        numeric_keys: Optional[List[str]] = None,
        ttl: Optional[int] = None,
    ) -> Any:
        """순차적으로(ENV -> File -> Default) 설정을 로드합니다."""
        try:
            if logging.getLogger().isEnabledFor(logging.DEBUG):
                logging.debug(
                    f"ConfigLoader.load('{name}') - core.config loaded: "
                    f"{_check_module_loaded('core.config')}"
                )

            # 1. Environment Variable Priority
            if env_json_var:
                env_data = ConfigLoader._load_from_env(
                    name,
                    env_json_var,
                    default,
                    required_keys,
                    sub_required_keys,
                    list_item_type,
                    numeric_keys,
                )
                if env_data is not None:
                    return env_data

            # 2. File Based Priority
            config_path = os.environ.get(env_path_var) if env_path_var else None
            if not config_path and file_name:
                config_path = os.path.join("configs", file_name)

            if config_path and os.path.exists(config_path):
                return ConfigLoader._load_from_file(
                    name,
                    config_path,
                    default,
                    merge_defaults,
                    required_keys,
                    sub_required_keys,
                    list_item_type,
                    numeric_keys,
                    ttl,
                )

            return default
        except Exception as e:
            logger.error(f"ConfigLoader.load() failed for '{name}': {e}")
            return default

    @staticmethod
    def _load_from_file(
        name: str,
        path: str,
        default: Any,
        merge_defaults: bool,
        required_keys: Optional[List[str]],
        sub_required_keys: Optional[List[str]],
        list_item_type: Optional[Any],
        numeric_keys: Optional[List[str]],
        ttl: Optional[int] = None,
    ) -> Any:
        """파일로부터 설정을 로드하고 핫 리로드 처리 (TTL 지원)"""
        try:
            # 경로 검증
            sanitized_path = ConfigLoader._cache_manager.sanitize_path(path)

            mtime = os.path.getmtime(sanitized_path)

            # 캐시 확인 (TTL 검사)
            cached_data = ConfigLoader._cache_manager.get_cached_config(
                sanitized_path, mtime, ttl
            )
            if cached_data is not None:
                return cached_data

            # 파일 크기 제한 (5MB)
            file_size = os.path.getsize(sanitized_path)
            if file_size > 5 * 1024 * 1024:
                logger.error(f"Config file too large (>5MB): {sanitized_path}")
                return default

            with open(sanitized_path, encoding="utf-8") as f:
                raw_data = json.load(f)

            # 병합 처리
            if (
                merge_defaults
                and isinstance(default, dict)
                and isinstance(raw_data, dict)
            ):
                combined_data = copy.deepcopy(default)
                data = deep_merge(combined_data, raw_data)
            else:
                data = raw_data

            # 유효성 검사
            val_data = validate(
                name,
                sanitized_path,
                data,
                default,
                required_keys,
                sub_required_keys,
                list_item_type,
                numeric_keys or [],
            )

            # 캐시 업데이트
            ConfigLoader._cache_manager.update_cache(sanitized_path, mtime, val_data)

            logger.info(f"Config '{name}' loaded from {sanitized_path}")
            return val_data

        except Exception as e:
            logger.error(f"Error loading {name} from {sanitized_path}: {e}")
            return default

    @staticmethod
    def load_track_config(track_code: str) -> Dict[str, Any]:
        """특정 경기장 특화 설정을 로드"""
        try:
            potential = [track_code.lower(), track_code.upper()]
            path = next(
                (
                    os.path.join("configs", "tracks", f"{n}.json")
                    for n in potential
                    if os.path.exists(os.path.join("configs", "tracks", f"{n}.json"))
                ),
                None,
            )

            if not path:
                return {}

            return cast(
                Dict[str, Any],
                ConfigLoader.load(
                    name=f"TRACK_{track_code}",
                    default={},
                    file_name=os.path.join("tracks", os.path.basename(path)),
                ),
            )
        except Exception as e:
            logger.error(f"Failed to load track config for {track_code}: {e}")
            return {}

    @staticmethod
    def reset_cache_mtime() -> None:
        """강제 재로드 유도"""
        ConfigLoader._cache_manager.reset_cache_mtime()

    @staticmethod
    def update_cached_config(
        name: str, new_data: Dict[str, Any], track_code: Optional[str] = None
    ) -> None:
        """메모리 내 직접 업데이트"""
        try:
            targets = ["scoring_strategy", "physics_factors"]
            file_name = f"{name.lower()}.json" if name.lower() in targets else None
            if not file_name:
                logging.warning(f"ConfigLoader: No file_name for '{name}'. Skip.")
                return

            path = os.path.join("configs", file_name)
            if path in ConfigLoader._cache_manager._cache:
                cached = ConfigLoader._cache_manager._cache[path]["data"]
                if isinstance(cached, dict) and isinstance(new_data, dict):
                    if track_code and track_code in cached.get("core_logic", {}):
                        deep_merge(cached["core_logic"][track_code], new_data)
                    else:
                        deep_merge(cached, new_data)
                    logger.debug(
                        f"Config '{name}' updated for '{track_code or 'N/A'}'."
                    )
                else:
                    logger.warning(f"Config '{name}': Not a dict. Skip.")
            else:
                logger.warning(f"Config '{name}' not found in cache.")
        except Exception as e:
            logger.error(f"Failed to update cached config '{name}': {e}")
