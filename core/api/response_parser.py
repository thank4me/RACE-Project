"""
Response Parser: API 응답 정규화 모듈
"""

import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def normalize_response(data: Any) -> List[Dict[str, Any]]:
    """
    KRA API의 계층 구조를 안전하게 리스트로 평탄화합니다.

    Args:
        data: API로부터 수신한 원본 데이터 (dict 또는 list).

    Returns:
        정규화된 아이템 리스트. 에러 시 빈 리스트 반환.
    """
    try:
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            return []

        res = data.get("response", {})
        if not isinstance(res, dict):
            return []

        body = res.get("body", {})
        header = res.get("header", {})

        # resultCode 검증
        if isinstance(header, dict) and header.get("resultCode") not in ["00", "0"]:
            err_code = header.get("resultCode")
            err_msg = header.get("resultMsg")
            logger.error(f"API Error Code: {err_code} | Msg: {err_msg}")
            return []

        if not isinstance(body, dict):
            return []

        items_container = body.get("items", {})
        if not isinstance(items_container, dict):
            return []

        items = items_container.get("item", [])
        if isinstance(items, list):
            return items
        if isinstance(items, dict):
            return [items]
        return []
    except Exception as e:
        logger.error(f"응답 정규화 실패: {e}")
        return []
