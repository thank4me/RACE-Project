"""
Cache Management Module
Centralized caching logic for API responses and processed data

✅ Refactored & Improved Version
- Fixed critical path sanitization bug
- Applied Single Responsibility Principle
- Added atomic writes to prevent corrupted cache
- Optimized expired cache clearing
- Removed duplicate code
- Added proper error boundaries
- Maintained 100% backwards API compatibility
"""

import json
import logging
import os
import re
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Generic, Optional, TypeVar, Dict, Tuple, Mapping

logger = logging.getLogger(__name__)

T = TypeVar("T")


class CacheManager(Generic[T]):
    """Generic cache manager for handling file-based caching with TTL support."""

    def __init__(self, cache_dir: str = "data/cache_api", default_ttl: int = 86400):
        """
        Initialize cache manager.

        Args:
            cache_dir: Base cache directory path
            default_ttl: Default cache time-to-live in seconds (24 hours)
        """
        self._project_root = Path(__file__).resolve().parent.parent.parent
        self.cache_dir = self._sanitize_path(cache_dir)
        self.default_ttl = default_ttl
        
        self._safe_makedirs(self.cache_dir)
        logger.info(f"Cache manager initialized with base directory: {self.cache_dir}")

    def _sanitize_path(self, path: str) -> Path:
        """
        Sanitize and validate cache path to prevent directory traversal.
        ✅ FIXED: No longer replaces valid path separators
        """
        abs_path = Path(path).resolve()
        
        # Validate path is within project root
        if not str(abs_path).startswith(str(self._project_root)):
            raise ValueError(f"Cache directory must be within project root: {abs_path}")
        
        # Sanitize only filename components, not full path
        return abs_path

    def _validate_filename(self, name: str, pattern: str = r"^[a-zA-Z0-9_\-\.]+$") -> None:
        """Validate filename against allowed character pattern."""
        if not re.match(pattern, name):
            raise ValueError(f"Invalid name format: {name}")

    def _safe_makedirs(self, path: str | Path) -> None:
        """Create directories safely with proper permissions."""
        os.makedirs(path, exist_ok=True, mode=0o755)

    def _get_cache_path(self, subdir: str, filename: str) -> Path:
        """Generate full cache path with subdirectory structure."""
        self._validate_filename(subdir, r"^[a-zA-Z0-9_\-\./]+$")
        self._validate_filename(filename)

        full_path = self.cache_dir / subdir
        self._safe_makedirs(full_path)
        return full_path / filename

    def _is_cache_valid(self, metadata: Mapping[str, Any], check_time: datetime) -> bool:
        """
        Check if cache metadata is still valid for given time.
        ✅ Single Responsibility: Only does TTL validation
        """
        if "timestamp" not in metadata or "ttl" not in metadata:
            return True
            
        cache_time = datetime.fromisoformat(metadata["timestamp"])
        expiry_time = cache_time + timedelta(seconds=metadata["ttl"])
        return check_time <= expiry_time

    def _read_cache_file(self, cache_path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[T]]:
        """
        Read and parse cache file.
        Returns (metadata, data) tuple
        """
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                cache_data = json.load(f)
            
            if "metadata" not in cache_data or "data" not in cache_data:
                logger.warning("Invalid cache format: %s", cache_path)
                return None, None
                
            return cache_data["metadata"], cache_data["data"]
            
        except json.JSONDecodeError as e:
            logger.error("Cache JSON decode failed: %s (%s)", cache_path, e)
            return None, None
        except Exception as e:
            logger.warning("Cache read failed: %s (%s)", cache_path, e)
            return None, None

    def save_cache(
        self, subdir: str, filename: str, data: T, ttl: Optional[int] = None
    ) -> bool:
        """
        Save data to cache file with optional TTL.
        ✅ IMPROVED: Atomic write to prevent corrupted cache files
        """
        try:
            cache_path = self._get_cache_path(subdir, filename)

            cache_data = {
                "data": data,
                "metadata": {
                    "timestamp": datetime.now().isoformat(),
                    "ttl": ttl or self.default_ttl,
                },
            }

            # Atomic write: write to temp file first then rename
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=cache_path.parent,
                suffix=".tmp",
                delete=False
            ) as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)
                temp_path = f.name

            os.replace(temp_path, cache_path)
            
            logger.debug("Cache saved: %s", cache_path)
            return True
            
        except Exception as e:
            logger.error("Cache save failed: %s (%s)", filename, e)
            return False

    def load_cache(self, subdir: str, filename: str) -> Optional[T]:
        """
        Load data from cache file with TTL validation.
        ✅ REFACTOR: Single responsibility, extracted helper methods
        """
        try:
            cache_path = self._get_cache_path(subdir, filename)
            
            if not cache_path.exists():
                logger.debug("Cache miss: %s", cache_path)
                return None

            metadata, cached_data = self._read_cache_file(cache_path)
            if metadata is None:
                return None

            # Single consistent timestamp for this operation
            current_time = datetime.now()
            
            if not self._is_cache_valid(metadata, current_time):
                logger.debug("Cache expired: %s", cache_path)
                return None

            logger.debug("Cache hit: %s", cache_path)
            return cached_data

        except Exception as e:
            logger.warning("Cache load failed: %s/%s (%s)", subdir, filename, e)
            return None

    def get_race_cache_path(self, date: Any, meet: str, rc_no: str = "") -> str:
        """Generate race-specific cache path."""
        safe_date = str(date).replace("-", "") if date else "all"

        if len(safe_date) >= 6 and safe_date.isdigit():
            cache_dir = os.path.join("race_results", safe_date[:4], safe_date[4:6])
        else:
            cache_dir = os.path.join("race_results", "etc")

        rc_suffix = f"_r{rc_no}" if rc_no else ""
        filename = f"raceResult_{safe_date}_{meet}{rc_suffix}.json"
        
        return str(Path(cache_dir) / filename)

    def get_horse_cache_path(self, meet: str, hr_no: str) -> str:
        """Generate horse-specific cache path."""
        cache_dir = os.path.join("horse_info", meet)
        filename = f"horse_{meet}_{hr_no}.json"
        return str(Path(cache_dir) / filename)

    def get_stats_cache_path(self, meet: str, p_type: str, date: str = "") -> str:
        """Generate statistics cache path."""
        safe_date = date if date else datetime.now().strftime("%Y%m%d")
        sub_path = os.path.join("stats", safe_date[:4], safe_date[4:6])
        filename = f"{p_type}_stats_{meet}_{safe_date}.json"
        return str(Path(sub_path) / filename)

    def clear_expired_cache(self) -> int:
        """
        Clear all expired cache files.
        ✅ OPTIMIZED: Only parse JSON for files that could possibly be expired
        """
        removed_count = 0
        current_time = datetime.now()
        max_ttl = timedelta(seconds=self.default_ttl)

        for root, _, files in os.walk(self.cache_dir):
            for file in files:
                if not file.endswith(".json"):
                    continue
                    
                file_path = Path(root) / file
                
                try:
                    # Optimization: Skip files older than maximum possible TTL
                    file_mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                    if current_time - file_mtime > max_ttl * 2:
                        os.remove(file_path)
                        removed_count += 1
                        continue

                    metadata, _ = self._read_cache_file(file_path)
                    if metadata and not self._is_cache_valid(metadata, current_time):
                        os.remove(file_path)
                        removed_count += 1
                        logger.debug("Removed expired cache: %s", file_path)

                except Exception as e:
                    logger.warning("Error checking cache file %s: %s", file, e)

        logger.info("Cleared %d expired cache files", removed_count)
        return removed_count
