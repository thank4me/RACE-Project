"""
KRA_API_Client: KRA OpenAPI 통신 모듈
"""

import sys
import logging
import xml.etree.ElementTree as ET
from pathlib import Path
from types import TracebackType

import requests
import requests.utils
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

sys.path.append(str(Path(__file__).resolve().parent.parent.parent))

from core import bootstrap

bootstrap.initialize()


logger = logging.getLogger(__name__)


class KRA_API_Client:
    # 상수 정의 (Magic Number 제거)
    DEFAULT_TIMEOUT = 15
    MAX_RETRIES = 3
    RETRY_BACKOFF = 1
    RETRY_STATUS_CODES = [404, 500, 502, 503, 504]
    LOG_TRUNCATE_LENGTH = 200
    
    def __init__(self, service_key: str):
        # ServiceKey 디코딩은 초기화시 한번만 실행
        self.service_key = requests.utils.unquote(service_key)
        self.base_url = "https://apis.data.go.kr/B551015"
        self.session = self._setup_session()

    def _setup_session(self) -> requests.Session:
        """재시도 로직이 포함된 requests 세션 설정"""
        session = requests.Session()
        
        retry_strategy = Retry(
            total=self.MAX_RETRIES,
            backoff_factor=self.RETRY_BACKOFF,
            status_forcelist=self.RETRY_STATUS_CODES,
            allowed_methods=["GET"],
            raise_on_status=False,
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session

    def close(self) -> None:
        """세션 리소스 정리"""
        self.session.close()

    def __enter__(self) -> "KRA_API_Client":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool | None:
        self.close()

    def _xml_to_dict(self, element) -> dict:
        """XML Element를 JSON 호환 딕셔너리로 변환"""
        result = {}
        
        # 속성 처리
        if element.attrib:
            result.update(element.attrib)
            
        for child in element:
            child_data = self._xml_to_dict(child) if len(child) > 0 else (child.text or "")
            
            if child.tag in result:
                # 이미 존재하는 태그는 리스트로 변환
                if not isinstance(result[child.tag], list):
                    result[child.tag] = [result[child.tag]]
                result[child.tag].append(child_data)
            else:
                result[child.tag] = child_data
                
        return result

    def _extract_items(self, response: dict) -> list:
        """API 응답에서 items/item 리스트 추출"""
        # Safe nested get 구현
        for key in ["response", "body", "items"]:
            response = response.get(key, {})
            if not isinstance(response, dict):
                return []
        
        items = response.get("item", [])
        return items if isinstance(items, list) else [items]

    def _parse_response_content(self, response: requests.Response) -> dict:
        """응답 컨텐츠 파싱 (JSON -> XML 폴백)"""
        text = response.text.strip()
        if not text:
            return {}

        # 1. JSON 시도
        if text.startswith(("{", "[")):
            try:
                return response.json()
            except Exception:
                pass
        
        # 2. XML 시도 (Fallback)
        if text.startswith(("<?xml", "<response")):
            try:
                root = ET.fromstring(text)
                return {"response": self._xml_to_dict(root)}
            except Exception as e:
                logger.error(f"XML 변환 실패: {e}")
        
        logger.error(f"알 수 없는 응답 형식: {text[:self.LOG_TRUNCATE_LENGTH]}")
        return {}

    def _request(self, api_id: str, operation: str, query_params: dict) -> dict:
        """HTTP GET 요청 실행"""
        url = f"{self.base_url}/{api_id}/{operation}".rstrip("/")
        
        # ServiceKey 파라미터 제외하고 복사
        params = {k: v for k, v in query_params.items() if k != "ServiceKey"}

        try:
            with self.session.get(
                url,
                params={**params, "ServiceKey": self.service_key},
                timeout=self.DEFAULT_TIMEOUT,
            ) as response:
                response.raise_for_status()
                return self._parse_response_content(response)
                
        except requests.exceptions.Timeout as e:
            logger.error(f"API 요청 타임아웃: {e}")
        except requests.exceptions.HTTPError as e:
            status_code = e.response.status_code
            content_sample = e.response.text[:self.LOG_TRUNCATE_LENGTH]
            logger.error(f"API HTTP 에러 ({status_code}): {content_sample}")
        except requests.exceptions.RequestException as e:
            logger.error(f"API 요청 오류: {e}")
            
        return {}

    def get_race_results(self, meet: str, date: str, rc_no: str = "") -> list:
        """경주 결과 조회"""
        params = {"meet": meet, "_type": "json"}
        if date:
            params["rc_date"] = date.replace("-", "")
        if rc_no:
            params["rc_no"] = rc_no

        result = self._request("API4_3", "raceResult_3", params)
        return self._extract_items(result)

    def get_entry_sheet(self, meet: str, date: str = None) -> list:
        """출전표 상세정보 수집"""
        params = {"meet": meet, "_type": "json"}
        if date:
            params["rcDate"] = date
        result = self._request("API26_2", "entrySheet_2", params)
        return self._extract_items(result)

    def get_horse_info(self, hr_no: str, meet: str = "1") -> dict:
        """경주마 상세정보 조회"""
        params = {
            "hr_no": hr_no,
            "meet": meet,
            "_type": "json",
            "numOfRows": "1",
            "pageNo": "1",
        }
        result = self._request("API8_2", "raceHorseInfo_2", params)
        items = self._extract_items(result)
        return items[0] if items else {}

    def get_jockey_stats(self, meet: str = "1") -> list:
        """기수 승률 통계 조회"""
        params = {
            "meet": meet,
            "_type": "json",
            "numOfRows": "300",
        }
        result = self._request("jkpresult", "getjkpresult", params)
        return self._extract_items(result)

    def get_trainer_stats(self, meet: str = "1") -> list:
        """조교사 승률 통계 조회"""
        params = {
            "meet": meet,
            "_type": "json",
            "numOfRows": "300",
        }
        result = self._request("trpresult", "gettrpresult", params)
        return self._extract_items(result)
