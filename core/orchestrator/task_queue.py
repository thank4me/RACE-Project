"""
Task Queue: 데이터 변환 큐 모듈
"""

import logging
from typing import Any, Dict

from core.api_client import KRA_API_Client
from core.db_helper import KRA_DB_Helper
from core.utils import parse_horse_weight

logger = logging.getLogger(__name__)


class TaskQueue:
    """데이터 변환 큐"""

    def __init__(self):
        # API 키는 환경 변수나 설정 파일에서 로드하는 것이 권장됩니다.
        # "dummy_key"는 테스트 환경에서만 사용해야 합니다.
        self.api_client = KRA_API_Client("dummy_key")
        self.db = KRA_DB_Helper()

    def build_horse_data(
        self, item: Dict[str, Any], stats: Dict[str, Any], meet: str, date: str
    ) -> Dict[str, Any]:
        """개별 마필의 API 데이터를 엔진용 딕셔너리로 변환합니다."""
        try:
            # 마필 무게(actual_weight, weight_delta) 파싱
            # parse_horse_weight 함수가 "0"과 같은 문자열도 처리할 수 있다고 가정합니다.
            w_curr, w_delta = parse_horse_weight(item.get("wgHr", "0"))

            # 기수명, 조교사명 추출 및 앞뒤 공백 제거
            jk_name: str = item.get("jkName", "").strip()
            tr_name: str = item.get("trName", "").strip()

            # 마필 상세 정보 조회 (API 클라이언트 사용)
            # API 호출 결과가 None일 경우 빈 딕셔너리로 대체하여 이후 KeyError 방지
            h_info: Dict[str, Any] = (
                self.api_client.get_horse_info(item.get("hrNo", ""), meet=meet) or {}
            )

            # 과거 DB에서 직전 경주의 기록 조회
            # DB 헬퍼의 get_historic_records는 날짜 이전의 기록을 limit=1으로 조회합니다.
            history: List[Dict[str, Any]] = self.db.get_historic_records(
                item.get("hrNo", ""), until_date=date, limit=1
            )
            # 조회된 기록이 있으면 직전 경주의 기수 승률을 가져오고, 없으면 0.0을 사용합니다.
            prev_jk_rate: float = history[0].get("jk_win_rate", 0.0) if history else 0.0

            # 엔진용 딕셔너리 생성
            # .get() 메서드의 기본값과 `or default` 패턴을 통합하여 불필요한 중복 제거
            # rating, age, actual_odds 등 숫자로 변환되는 값들에 대해 기본값 0 또는 0.0 사용
            horse_data = {
                "no": str(item.get("chulNo", "0")),  # 출주 번호
                "name": item.get("hrName", "Unknown"),  # 마필 이름
                "actual_weight": w_curr,  # 실제 무게
                "weight_delta": w_delta,  # 무게 변화량
                "current_weight": w_curr,  # 현재 무게 (actual_weight와 동일하게 사용)
                "actual_payload": float(item.get("wgBudam", 0.0)),  # 실제 부담 중량
                "jockey_recent_win_rate": stats["jockeys"].get(
                    jk_name, 0.0
                ),  # 기수 최근 승률
                "trainer_recent_win_rate": stats["trainers"].get(
                    tr_name, 0.0
                ),  # 조교사 최근 승률
                "rating": int(item.get("rating", 0)),  # 레이팅 (기본값 0)
                "age": int(item.get("age", 0)),  # 나이 (기본값 0)
                "sex": item.get("sex", "").strip(),  # 성별
                "total_prize": float(h_info.get("totalChaksunAmt", 0.0)),  # 총 상금
                "recent_year_1st": int(
                    h_info.get("recentYearFirstCnt", 0)
                ),  # 최근 1년간 1위 횟수
                "actual_odds": float(item.get("winOdds", 0.0)),  # 실제 배당률
                "prev_jockey_recent_win_rate": prev_jk_rate,  # 이전 기수 최근 승률
            }
            return horse_data

        # 각 함수 호출 및 데이터 처리 과정에서 발생할 수 있는 예외를 구체적으로 처리
        except FileNotFoundError as e:
            logger.error(f"데이터 파일/DB 접근 오류: {e}")
            # 오류 발생 시 빈 딕셔너리 반환 또는 기본값 설정 등 전략 결정 필요
            return {}
        except (OSError, ConnectionError) as e:
            logger.error(f"API 또는 DB 연결/접근 오류: {e}")
            return {}
        except KeyError as e:
            logger.error(
                f"필수 데이터 누락 (KeyError): {e} - item: {item}, stats: {stats}"
            )
            return {}
        except ValueError as e:
            logger.error(f"데이터 타입 변환 오류: {e} - item: {item}")
            return {}
        except Exception as e:
            # 예상치 못한 다른 모든 오류를 기록
            logger.error(
                f"마필 데이터 빌드 중 알 수 없는 오류 발생: {e}", exc_info=True
            )
            return {}
