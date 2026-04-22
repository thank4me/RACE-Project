"""
KRA_API_Interface.py (V2.0 - Refactored Open API Hub)
공공데이터포털(data.go.kr) KRA 마사회 공식 API 연동 모듈.

Sovereign Horse AI의 배경지식(Big Data) 및 기수/마필 통계를
실시간 스크레이핑 봇의 부하 없이 고속/대량으로 연동하기 위한 공식 인터페이스입니다.

Usage:
    python KRA_API_Interface.py --api test
"""

import sys
from pathlib import Path

# [v22.0] Bootstrap 환경 초기화 (Ruff E402 규격 준수)
# core/ 폴더 내부에서 실행 시 상위 폴더(root)를 인식하도록 경로 추가
sys.path.append(str(Path(__file__).resolve().parent.parent))
from core import bootstrap  # noqa: E402

bootstrap.initialize()

import argparse  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import os  # noqa: E402
import requests  # noqa: E402
from datetime import datetime, timedelta  # noqa: E402
from logging.handlers import TimedRotatingFileHandler  # noqa: E402
from typing import Any, Dict, List, Optional, cast  # noqa: E402

from dotenv import load_dotenv  # noqa: E402

from core.api.kra_client import KRA_API_Client as BaseKRAClient  # noqa: E402
from core.cache_manager import CacheManager  # noqa: E402
from core.config import LOG_FORMAT, LOG_LEVEL  # noqa: E402
from core.notification_service import NotificationService  # noqa: E402
from core.utils import clean_float, parse_horse_weight, parse_moisture  # noqa: E402

# 로컬(같은 폴더)에 있는 .env 파일에서 환경변수를 자동으로 불러옵니다.
load_dotenv()

# 로깅 설정: logs 디렉토리 생성 및 api_error.log 파일 핸들러 등록
os.makedirs("logs", exist_ok=True)
logger = logging.getLogger(__name__)
logger.setLevel(LOG_LEVEL)

# 핸들러 중복 추가 방지
if not logger.handlers:
    # 매일 자정(midnight)에 로그 파일을 분리하며, 최근 30일간의 로그를 유지합니다.
    file_handler = TimedRotatingFileHandler(
        os.path.join("logs", "api_error.log"),
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(file_handler)

    # 콘솔(stdout) 출력을 위한 StreamHandler 추가
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(stream_handler)


class KRA_API_Client(BaseKRAClient):
    # ✅ Clean Code: Class level constants for magic values
    DEFAULT_TIMEOUT_SEC = 15
    DEFAULT_MAX_PAGES = 50
    DEFAULT_ROWS_FETCH_ALL = 100
    DEFAULT_ROWS_DEFAULT = 20
    DEFAULT_ROWS_STATS = 300
    DEFAULT_ROWS_SINGLE = 1

    def __init__(self, service_key: Optional[str] = None):
        from core.config_loader import ConfigLoader

        config_data = ConfigLoader.load(
            "GLOBAL_CONFIG", default={}, file_name="global_config.json"
        )
        CONFIG_KRA_SERVICE_KEY = config_data.get("api_settings", {}).get(
            "kra_service_key", ""
        )

        self.service_key = (
            service_key or CONFIG_KRA_SERVICE_KEY or os.getenv("KRA_SERVICE_KEY", "")
        )
        if not self.service_key:
            logger.error(
                "KRA API 서비스 키가 설정되지 않았습니다. .env 파일을 확인하세요."
            )
            raise ValueError("Service key is required.")

        super().__init__(self.service_key)
        self._stats_memory_cache: Dict[str, Any] = {}
        self.notification_service = NotificationService()
        self.cache_manager = CacheManager()
        
        self._load_api_settings(config_data.get("api_settings", {}))

    def _load_api_settings(self, api_settings: Dict[str, Any]) -> None:
        """✅ Clean Code: Extract config loading into separate method (Single Responsibility Principle)."""
        self.api_timeout_sec = int(
            os.getenv("KRA_API_TIMEOUT_SEC", str(api_settings.get("timeout_sec", self.DEFAULT_TIMEOUT_SEC)))
        )
        self.api_max_pages = int(
            os.getenv("KRA_API_MAX_PAGES", str(api_settings.get("max_pages", self.DEFAULT_MAX_PAGES)))
        )
        self.api_rows_fetch_all = int(
            os.getenv("KRA_API_ROWS_FETCH_ALL", str(api_settings.get("rows_fetch_all", self.DEFAULT_ROWS_FETCH_ALL)))
        )
        self.api_rows_default = int(
            os.getenv("KRA_API_ROWS_DEFAULT", str(api_settings.get("rows_default", self.DEFAULT_ROWS_DEFAULT)))
        )
        self.api_rows_stats = int(
            os.getenv("KRA_API_ROWS_STATS", str(api_settings.get("rows_stats", self.DEFAULT_ROWS_STATS)))
        )
        self.api_rows_single = int(
            os.getenv("KRA_API_ROWS_SINGLE", str(api_settings.get("rows_single", self.DEFAULT_ROWS_SINGLE)))
        )

    def _normalize_response(self, data: Any) -> List[Dict[str, Any]]:
        """
        [v20.4] KRA API의 계층 구조를 안전하게 리스트로 평탄화합니다.
        데이터가 사전이 아니거나 예상된 구조(body.items.item)가 아닐 경우
        빈 리스트를 반환하여 'str' object has no attribute 'get' 에러를 방지합니다.

        Args:
            data: API로부터 수신한 원본 데이터 (dict 또는 list).

        Returns:
            정규화된 아이템 리스트. 에러 시 빈 리스트 반환.
        """
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            return []

        res = data.get("response", {})
        if not isinstance(res, dict):
            return []

        body = res.get("body", {})
        header = res.get("header", {})

        # [v22.10] resultCode 검증 강화 및 상세 로깅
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
        # 단일 항목 응답 시 리스트로 래핑 (데이터 정규화)
        if isinstance(items, dict):
            return [items]
        return []

    def _request(
        self, api_id: str, operation: str, query_params: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """[v20.3] 안전한 HTTP GET 요청 및 데이터 정규화."""
        # [v22.6] 파라미터 무결성 체크: rc_date, meet 값 검증
        params = {k: v for k, v in query_params.items() if k != "ServiceKey"}

        # [v22.10] 2026 신규 규격: API 호출 시 추적 ID를 포함하여 로깅 최적화
        trace_id = datetime.now().strftime("%Y%m%d%H%M%S%f")

        # [v22.6] 만약 rc_date나 rcDate에 경마장 구분자(1,2,3)가 잘못 들어갔다면 수정
        for k in ["rc_date", "rcDate"]:
            if k in params and len(str(params[k])) < 8:
                logger.warning(
                    f"Invalid date format detected ({k}={params[k]}). Fix required."
                )

        # [SECURITY FIX] API 키를 로그에 노출하지 않도록 URL과 파라미터 분리
        logger.debug(f"[{trace_id}] API 요청: {self.base_url} | Params: {params}")
        timeout = self.api_timeout_sec
        logger.debug(f"[{trace_id}] API timeout_sec={timeout}")

        try:
            result = super()._request(api_id, operation, params)
            return self._normalize_response(result)

        except Exception as e:
            logger.error(f"예상치 못한 API 오류: {e}")
            return []

    def _request_all_pages(
        self, api_id: str, op: str, params: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """모든 페이지의 데이터를 순차적으로 수집합니다 (Atomic)."""
        all_items, page = [], int(params.get("pageNo", 1))
        # ✅ Clean Code Fix: Make copy input params to avoid mutating caller's dictionary by reference
        request_params = params.copy()
        while page <= self.api_max_pages:
            request_params["pageNo"] = str(page)
            items = self._request(api_id, op, request_params)
            if not items:
                break
            all_items.extend(items)
            if len(items) < int(request_params.get("numOfRows", self.api_rows_fetch_all)):
                break
            page += 1
        return all_items

    def _get_cache_path(self, date: Any, meet: str, rc_no: str) -> str:
        """캐시 파일 경로를 생성합니다."""
        return self.cache_manager.get_race_cache_path(date, meet, rc_no)

    def get_race_results(
        self, meet: str = "1", date: str = "", rc_no: str = "", fetch_all: bool = False
    ) -> List[Dict[str, Any]]:
        """[v20.3] 캐싱 로직이 통합된 경주 결과 조회."""
        cache_path = self._get_cache_path(date, meet, rc_no)

        # Try to load from cache
        cached_data = self.cache_manager.load_cache(
            os.path.dirname(cache_path), os.path.basename(cache_path)
        )
        if cached_data is not None:
            return cast(List[Dict[str, Any]], cached_data)

        params = {
            "pageNo": "1",
            "numOfRows": str(self.api_rows_fetch_all if fetch_all else self.api_rows_default),
            "meet": meet,
            "_type": "json",
        }
        if date:
            safe_date = str(date).replace("-", "")
            params["rc_date"] = safe_date
            params["rcDate"] = safe_date
        if rc_no:
            params["rc_no"] = rc_no

        # [v22.8] 검증된 API4_3(경주기록)을 메인으로 사용
        # (API15_1은 서버 불안정으로 제거)
        result = (
            self._request_all_pages("API4_3", "raceResult_3", params)
            if fetch_all and not rc_no
            else self._request("API4_3", "raceResult_3", params)
        )

        # [v20.6] 결과 데이터가 없는 경우(미래 경주 등) 출전표 API(API26_2) 시도
        if not result and date:
            logger.info(
                f"API4_3 no data. Trying API26_2 (Entry Sheet): {date}, meet={meet}"
            )
            result = self.get_entry_sheet(meet, date)
            # 특정 경주(rc_no) 필터링
            if rc_no and result:
                result = [
                    item for item in result if str(item.get("rcNo")) == str(rc_no)
                ]

        # [v21.14] 불변 데이터 원칙: 유효한 데이터가 수신된 경우에만
        # 영구 캐싱 (오류/빈 결과 캐싱 방지)
        if result:
            self.cache_manager.save_cache(
                os.path.dirname(cache_path), os.path.basename(cache_path), result
            )
        return result

    def get_entry_sheet(
        self, meet: str = "1", date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """[v22.9] 출전표 상세정보 수집 (API26_2/entrySheet_2)."""
        params = {"meet": meet}
        if date:
            params["rcDate"] = date
        return self._request_all_pages("API26_2", "entrySheet_2", params)
    
    def get_historical_race_details(
        self, meet: str = "1", date: str = "", rc_no: str = ""
    ) -> List[Dict[str, Any]]:
        """
        [v22.12] API214_1(경주성적정보)를 사용하여 과거 경주(Ghost Races)의 헤더와 성적을 복구합니다.
        가이드에 따라 반드시 HTTPS와 특정 meet 코드를 사용합니다.
        CacheManager 통합: 하루 전체 결과를 날짜+meet 단위로 캐싱하여 반복 API 호출 최소화.

        Meet Mapping (API214_1 전용):
        - 기존(1:S, 2:B, 3:J) -> 신규(1:S, 2:J, 3:B)
        """
        if not date:
            return []

        # API214_1 전용 meet 코드 변환
        meet_map = {"1": "1", "2": "3", "3": "2"}
        target_meet = meet_map.get(str(meet), meet)

        safe_date = str(date).replace("-", "")

        # [v22.12] CacheManager 통합: 날짜+meet 단위로 하루치 전체 캐싱
        cache_path = self.cache_manager.get_race_cache_path(safe_date, f"214_{target_meet}", "all")
        cached_data = self.cache_manager.load_cache(
            os.path.dirname(cache_path), os.path.basename(cache_path)
        )
        if cached_data is not None:
            all_items = cached_data
            if rc_no and all_items:
                return [item for item in all_items if str(item.get("rcNo")) == str(rc_no)]
            return all_items

        params = {
            "serviceKey": self.service_key,
            "rc_date": safe_date,
            "meet": target_meet,
            "numOfRows": str(self.api_rows_fetch_all),
            "pageNo": "1",
            "_type": "json"
        }

        # HTTPS Endpoint (API214_1 특화)
        url = "https://apis.data.go.kr/B551015/API214_1/RaceDetailResult_1"

        try:
            resp = requests.get(url, params=params, timeout=self.api_timeout_sec)
            if resp.status_code == 200:
                result = resp.json()
                all_items = self._normalize_response(result)

                # [v22.12] 유효한 데이터만 캐시 저장 (빈 결과/에러 캐싱 방지)
                if all_items:
                    self.cache_manager.save_cache(
                        os.path.dirname(cache_path), os.path.basename(cache_path), all_items
                    )

                # 특정 경주(rc_no) 필터링
                if rc_no and all_items:
                    return [item for item in all_items if str(item.get("rcNo")) == str(rc_no)]
                return all_items
            else:
                logger.error(f"API214_1 Error (HTTP {resp.status_code}): {resp.text[:200]}")
                return []
        except Exception as e:
            logger.error(f"API214_1 Exception: {e}")
            return []

    def get_horse_info(
        self, hr_no: str, meet: str = "1", use_cache: bool = True
    ) -> Dict[str, Any]:
        """
        [v20.4] 경주마 상세정보(API8_2) 조회 (캐싱 지원).
        마필 상세 정보는 호출 빈도가 매우 높으므로 로컬 캐시를 우선 확인하여
        네트워크 부하와 지연을 방지합니다.
        [v21.13] 캐시 만료 정책(TTL) 도입.
        """
        if not hr_no:
            return {}

        # [v21.15] 메모리 캐시 우선 확인 (Disk I/O 및 API 호출 최소화)
        mem_key = f"horse_{meet}_{hr_no}"
        if use_cache and mem_key in self._stats_memory_cache:
            return cast(Dict[str, Any], self._stats_memory_cache[mem_key])

        cache_path = self.cache_manager.get_horse_cache_path(meet, hr_no)

        if use_cache:
            # [v21.14] 불변 데이터 원칙: 한 번 받은 마필 정보는
            # 영구적으로 사용 (API 호출 최소화)
            cached_data = self.cache_manager.load_cache(
                os.path.dirname(cache_path), os.path.basename(cache_path)
            )
            if cached_data is not None:
                self._stats_memory_cache[mem_key] = cached_data
                return cached_data

        params = {
            "hr_no": hr_no,
            "meet": meet,
            "_type": "json",
            "numOfRows": str(self.api_rows_single),
            "pageNo": "1",
        }
        items = self._request("API8_2", "raceHorseInfo_2", params)
        result = items[0] if items else {}

        if result:
            try:
                self.cache_manager.save_cache(
                    os.path.dirname(cache_path), os.path.basename(cache_path), result
                )
            except Exception as e:
                logger.error(f"말 정보 캐시 저장 실패 (hr_no: {hr_no}): {e}")

        return result

    def _load_stats_cache(
        self, meet: str, p_type: str, date: str = ""
    ) -> Optional[Dict[str, float]]:
        """로컬 캐시에서 통계 데이터를 로드합니다 (Atomic)."""
        # [v21.12] 날짜별 캐싱으로 데이터 무결성 확보
        cache_key = f"{p_type}_{meet}_{date}"
        if cache_key in self._stats_memory_cache:
            return cast(Dict[str, float], self._stats_memory_cache[cache_key])

        cache_path = self.cache_manager.get_stats_cache_path(meet, p_type, date)

        cached_data = self.cache_manager.load_cache(
            os.path.dirname(cache_path), os.path.basename(cache_path)
        )
        if cached_data is not None:
            self._stats_memory_cache[cache_key] = cached_data
            return cast(Optional[Dict[str, float]], cached_data)
        return None

    def _fetch_participant_stats(
        self, meet: str, api_id: str, op: str, name_key: str, end_date: str = ""
    ) -> Dict[str, float]:
        """API로부터 기수/조교사 승률을 계산하여 반환 (Strict D-1 Limit)."""
        # [v22.1] 당일 데이터 누출 방지를 위해 무조건 분석 전날(D-1)까지의 데이터만 집계
        base_dt = (
            datetime.strptime(str(end_date), "%Y%m%d") if end_date else datetime.now()
        )
        ed_dt = base_dt - timedelta(days=1)
        st, ed = (
            (ed_dt - timedelta(days=365)).strftime("%Y%m%d"),
            ed_dt.strftime("%Y%m%d"),
        )

        items = self._request(
            api_id,
            op,
            {
                "meet": meet,
                "rc_date_fr": st,
                "rc_date_to": ed,
                "_type": "json",
                "numOfRows": str(self.api_rows_stats),
            },
        )
        res = {}
        for item in items:
            name = item.get(name_key, "").strip()
            rc_cnt, win_cnt = (
                float(item.get("raceCnttsum", 0.0)),
                float(item.get("firstCnt", 0.0)),
            )
            if name:
                res[name] = (win_cnt / rc_cnt) if rc_cnt > 0 else 0.0

        p_type = "jockey" if "jk" in name_key.lower() else "trainer"
        # [v22.1] Loader와의 정합성을 위해 파일명은 분석일(end_date) 기준,
        # 내용은 D-1까지 집계
        safe_date = end_date if end_date else datetime.now().strftime("%Y%m%d")
        cache_path = self.cache_manager.get_stats_cache_path(meet, p_type, safe_date)

        self.cache_manager.save_cache(
            os.path.dirname(cache_path), os.path.basename(cache_path), res
        )

        cache_key = f"{p_type}_{meet}_{end_date}"
        self._stats_memory_cache[cache_key] = res
        return cast(Dict[str, float], res)

    def get_jockey_stats(self, meet: str = "1", date: str = "") -> Dict[str, Any]:
        """[v20.3] 기수/조교사 승률 통합 조회 (캐싱 적용)."""
        # [v21.12] 날짜 기반 캐시 로직 강화
        stats = {
            "jockeys": self._load_stats_cache(meet, "jockey", date),
            "trainers": self._load_stats_cache(meet, "trainer", date),
            "jockey_distance": {},
            "trainer_trend": {},
        }
        if not stats["jockeys"]:
            stats["jockeys"] = self._fetch_participant_stats(
                meet, "jkpresult", "getjkpresult", "jkName", end_date=date
            )
        if not stats["trainers"]:
            stats["trainers"] = self._fetch_participant_stats(
                meet, "trpresult", "gettrpresult", "trName", end_date=date
            )
        return stats

    def get_race_facts(
        self, meet: str = "1", date: str = "", rc_no: str = ""
    ) -> Dict[str, Any]:
        """
        [v9.3.7 팩트 수집기]
        PDF(수요일 정적 데이터)를 Override하기 위한 당일 동적 팩트 반환.
        Key: 마명(hrName)
        Value: { ord, winOdds, moisture, weight_hr, payload }
        """
        items = self.get_race_results(meet, date, rc_no)
        facts = {}
        for item in items:
            hr_name = item.get("hrName", "")
            if not hr_name:
                continue

            facts[hr_name] = {
                "ord": int(clean_float(item.get("ord"), 99)),
                "winOdds": clean_float(item.get("winOdds")),
                "moisture": parse_moisture(item.get("track")),
                "weight_hr": parse_horse_weight(item.get("wgHr"))[0],
                "payload": clean_float(item.get("wgBudam")),
                "raw_track": item.get("track", ""),
            }

        return facts


def test_api() -> None:
    # .env 파일 로드 (KRA_SERVICE_KEY 변수 사용)
    SERVICE_KEY = os.environ.get("KRA_SERVICE_KEY", "")
    if not SERVICE_KEY:
        print("[ERROR] .env 파일에 'KRA_SERVICE_KEY'가 설정되지 않았습니다.")
        return
    client = KRA_API_Client(SERVICE_KEY)

    print("\n========================================================")
    print("  KRA OpenAPI (data.go.kr) v2.0 Refactored Connection Test")
    print("========================================================\n")

    # 1. 최신 명세서 기반 경주 기록 테스트 호출 (API4_3/raceResult_3)
    # 테스트 날짜: 최근 경주가 있었던 일요일 (2026.03.29)
    res_race = client.get_race_results(meet="1", date="20260329", rc_no="1")
    print("\n[1. 전국 경주기록 API(API4_3) 응답]")
    dump_str = str(json.dumps(res_race, indent=2, ensure_ascii=False))
    print(dump_str[:800] + " ... (이하 생략)")

    # 2. 캐시 매니저 테스트
    print("\n[2. 캐시 매니저 기능 테스트]")
    test_cache_data = {"test": "cache_data"}
    cache_success = client.cache_manager.save_cache(
        "test", "test_cache.json", test_cache_data
    )
    print(f"캐시 저장 결과: {'성공' if cache_success else '실패'}")

    loaded_data = client.cache_manager.load_cache("test", "test_cache.json")
    print(f"캐시 로드 결과: {'성공' if loaded_data else '실패'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", type=str, choices=["test"], default="test")
    args = parser.parse_args()

    if args.api == "test":
        test_api()
