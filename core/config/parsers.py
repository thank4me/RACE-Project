"""
Parsers: 설정 파서 모듈
"""

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


def deep_merge(base: Any, update: Any) -> Any:
    """딕셔너리와 리스트를 재귀적으로 병합하여 설정 확장 지원"""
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


class JSONParser:
    """JSON 파서"""

    @staticmethod
    def parse(file_path: str) -> Any:
        """JSON 파일 파싱"""
        try:
            with open(file_path, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"File not found: {file_path}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode failed: {file_path} ({e})")
            return None
        except Exception as e:
            logger.error(f"Unexpected error reading {file_path}: {e}")
            return None


class YAMLParser:
    """YAML 파서"""

    @staticmethod
    def parse(file_path: str) -> Any:
        """YAML 파일 파싱"""
        try:
            import yaml

            with open(file_path, encoding="utf-8") as f:
                return yaml.safe_load(f)
        except ImportError:
            logger.error("YAML 파서를 사용하려면 PyYAML이 필요합니다.")
            return None
        except Exception as e:
            logger.error(f"YAML 파싱 실패: {file_path} ({e})")
            return None
