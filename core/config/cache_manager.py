"""
Configuration Cache Manager Module
설정 캐시 관리 로직 분리
"""

import logging
import os
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class ConfigCacheManager:
    """설정 파일 캐시 관리"""

    def __init__(self, max_cache_size: int = 100, default_ttl: int = 3600):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._max_cache_size = max_cache_size
        self._default_ttl = default_ttl

    def get_cached_config(
        self, path: str, mtime: float, ttl: Optional[int] = None
    ) -> Optional[Any]:
        """캐시에서 설정 가져오기 (TTL 검사 포함)"""
        if path in self._cache and self._cache[path]["mtime"] == mtime:
            cache_data = self._cache[path]
            cache_time = cache_data.get("timestamp", datetime.now())
            cache_ttl = ttl or self._default_ttl

            if datetime.now() > cache_time + timedelta(seconds=cache_ttl):
                logger.debug(f"Cache expired for {path}")
            else:
                logger.debug(f"Cache hit for {path}")
                return cache_data["data"]
        return None

    def update_cache(self, path: str, mtime: float, data: Any) -> None:
        """캐시 업데이트"""
        self._cache[path] = {
            "mtime": mtime,
            "timestamp": datetime.now(),
            "data": data,
        }

        # 캐시 크기 관리
        if len(self._cache) > self._max_cache_size:
            self._clean_old_cache()

    def _clean_old_cache(self) -> None:
        """오래된 캐시 항목 정리 (LRU 방식)"""
        try:
            if not self._cache or len(self._cache) <= self._max_cache_size:
                return

            # 가장 오래된 항목 찾기
            oldest_path = min(
                self._cache.keys(),
                key=lambda p: self._cache[p]["timestamp"],
            )

            del self._cache[oldest_path]
            logger.debug(f"Removed oldest cache entry: {oldest_path}")

        except Exception as e:
            logger.warning(f"Cache cleanup failed: {e}")

    def reset_cache_mtime(self) -> None:
        """강제 재로드 유도"""
        try:
            for path in self._cache:
                self._cache[path]["mtime"] = 0
            logger.info("Config cache: All cached mtimes invalidated.")
        except Exception as e:
            logger.error(f"Failed to reset cache mtime: {e}")

    def sanitize_path(self, path: str) -> str:
        """설정 파일 경로 검증 및 sanitization"""
        import re
        from pathlib import Path

        # 절대 경로로 변환
        abs_path = os.path.abspath(path)

        # 프로젝트 루트 디렉토리 검증
        project_root = Path(__file__).resolve().parent.parent.parent.parent
        if not str(abs_path).startswith(str(project_root)):
            raise ValueError(f"Config path must be within project root: {abs_path}")

        # 위험한 문자 제거 (경로 구분자 \ / 및 드라이브 기호 : 는 유지)
        sanitized = re.sub(r"[*?\"<>|]", "_", abs_path)
        return sanitized
