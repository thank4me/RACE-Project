import logging
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable

import pandas as pd

logger = logging.getLogger(__name__)

# Constants
DEFAULT_DB_PATH = "db/KRA_QUAD.db"
DEFAULT_ELO_RATING = 1500.0
DEFAULT_LATENT_ABILITY = 100.0
DEFAULT_UNCERTAINTY = 10.0
DISQUALIFIED_ORDER = 99
MEET_CODES = ("1", "2", "3")
TRACK_CODE_MAPPING = {"1": "서울", "2": "부산경남", "3": "제주"}

NUMERIC_PATTERN = re.compile(r"[-+]?\d*\.?\d+")

# Lazy imported types
KRA_API_Client: Optional[type] = None

# Repository root setup (executed ONCE at module load only)
repo_root = Path(__file__).resolve().parents[4]
repo_root_str = str(repo_root)

def _initialize_module_import_path() -> None:
    """Initialize module import path safely - called once at module load."""
    if repo_root_str not in sys.path:
        sys.path.insert(0, repo_root_str)

_initialize_module_import_path()


def parse_numeric(value: object) -> float:
    """Parse numeric values safely from mixed KRA payload fields."""
    if value is None:
        return 0.0
    text = str(value).strip()
    if not text:
        return 0.0
    match = NUMERIC_PATTERN.search(text)
    return float(match.group()) if match else 0.0


def _resolve_db_path(database_path: Optional[str]) -> str:
    """
    Resolve the SQLite DB path consistently from repository root.

    `database_path` may be a relative path like `db/KRA_QUAD.db` (recommended in params).
    """
    path_str = database_path or DEFAULT_DB_PATH
    p = Path(path_str)
    return str(p) if p.is_absolute() else str((repo_root / p).resolve())


def _normalize_track_code(value: Any) -> str:
    """
    Normalize track codes to the canonical DB representation.

    Historically the DB contains both numeric codes ("1","2","3") and Korean names.
    We standardize to names to match the majority of existing rows.
    """
    s = str(value).strip()
    return TRACK_CODE_MAPPING.get(s, s)


def _ensure_core_imports() -> None:
    """Ensure core module imports are available (lazy import to avoid circular imports)."""
    global KRA_API_Client
    
    if KRA_API_Client is not None:
        return
    
    from core.api_client import KRA_API_Client as ClientImpl
    KRA_API_Client = ClientImpl


def fetch_race_data_range(
    start_date: str,
    end_date: str,
    force_fetch: bool,
    data_schema: Dict[str, Any],
    database_path: str,
) -> Dict[str, pd.DataFrame]:
    """
    [v30.0] 설정 중심(Config-Driven) 데이터 수집 노드.
    PartitionedDataset 대응을 위해 날짜별 Dict[str, pd.DataFrame]을 반환합니다.
    """
    _ensure_core_imports()
    logger = logging.getLogger(__name__)
    
    # Import here to avoid circular imports
    from core.db_helper import KRA_DB_Helper
    
    db_helper = KRA_DB_Helper(db_path=_resolve_db_path(database_path))

    def get_val(obj, path):
        """중첩된 객체 속성 추출 헬퍼"""
        for part in path.split('.'):
            if obj is None:
                return None
            if part == 'item':
                continue
            obj = getattr(obj, part, None)
        return obj
    
    start_str = str(start_date)
    end_str = str(end_date)
    
    # 1. DB에서 기존 데이터 확인
    existing_dates = set()
    if not force_fetch:
        try:
            with db_helper._get_connection() as conn:
                query = "SELECT DISTINCT race_date FROM races WHERE race_date BETWEEN ? AND ?"
                existing_dates = set(pd.read_sql(query, conn, params=(start_str, end_str))['race_date'].tolist())
        except Exception as e:
            logger.warning(f"기존 데이터 조회 실패: {e}")

    # 2. 수집 대상 날짜 계산
    try:
        start_dt = datetime.strptime(start_str, "%Y%m%d")
        end_dt = datetime.strptime(end_str, "%Y%m%d")
    except ValueError as e:
        logger.error(f"날짜 형식 오류: {e}")
        return pd.DataFrame()

    all_dfs = []
    
    # Existing data loading
    if existing_dates and not force_fetch:
        try:
            with db_helper._get_connection() as conn:
                query = """
                SELECT
                    -- [v30.0] LEFT JOIN: 대체마(chul_no 11/12 등 race_entries 미등록) 포함
                    -- entry 미보유 마필의 hr_no/jk_no/tr_no/weight/payload는 NULL → fillna(0) 처리
                    COALESCE(e.race_date, rr.race_date) as rcDate,
                    COALESCE(e.track_code, rr.track_code) as meet,
                    COALESCE(e.rc_no, rr.rc_no) as rcNo,
                    COALESCE(e.chul_no, rr.chul_no) as chulNo,
                    e.hr_no as hrNo, e.jk_no as jkNo, e.tr_no as trNo,
                    e.weight as wgHr, e.payload as wgBudam, r.distance as rcDist,
                    r.moisture as track, rr.ord as ord, r.weather as weather,
                    COALESCE(e.elo_rating, 1500.0) as elo_rating,
                    COALESCE(e.latent_ability, 100.0) as latent_ability,
                    COALESCE(e.uncertainty, 10.0) as uncertainty
                FROM race_results rr
                LEFT JOIN race_entries e ON e.race_date = rr.race_date
                                        AND e.track_code = rr.track_code
                                        AND e.rc_no = rr.rc_no
                                        AND e.chul_no = rr.chul_no
                LEFT JOIN races r ON rr.race_date = r.race_date
                                  AND rr.track_code = r.track_code
                                  AND rr.rc_no = r.rc_no
                WHERE rr.race_date BETWEEN ? AND ?
                  AND rr.ord != 99  -- 실격/취소 제외
                  AND (rr.finish_time IS NULL OR rr.finish_time > 0)  -- finish_time=0(무효) 제외
                """
                db_df = pd.read_sql(query, conn, params=(start_str, end_str))
                if not db_df.empty:
                    db_df['is_new'] = False
                    all_dfs.append(db_df)
                    logger.info(f"[DB] 기존 데이터 {len(db_df)}건 로드")
        except Exception as e:
            logger.warning(f"DB 데이터 로드 실패: {e}")

    # 3. 신규 데이터 수집 (API)
    client = KRA_API_Client()
    from core.data_processor import KRADataProcessor
    processor = KRADataProcessor()
    
    current_dt = start_dt
    while current_dt <= end_dt:
        date_str = current_dt.strftime("%Y%m%d")
        if force_fetch or date_str not in existing_dates:
            for meet in MEET_CODES:
                try:
                    meet_norm = _normalize_track_code(meet)
                    logger.info(f"[API] 수집 중: {date_str} (meet:{meet})")
                    raw_data = client.get_race_results(meet, date_str, fetch_all=True)
                    is_entry_only = False
                    if not raw_data:
                        raw_data = client.get_entry_sheet(meet, date_str)
                        is_entry_only = True
                    
                    if raw_data:
                        processed = processor.process_race_results(raw_data, is_entry_only=is_entry_only)
                        # DataFrame 변환
                        current_entries = []
                        for item in processed:
                            entry = {}
                            for col_info in data_schema.get("columns", []):
                                name = col_info["name"]
                                source = col_info.get("source")
                                
                                if name == "rcDate":
                                    entry[name] = date_str
                                elif name == "meet":
                                    entry[name] = meet_norm
                                elif name == "is_new":
                                    entry[name] = True
                                elif source:
                                    entry[name] = get_val(item, source)
                                else:
                                    # 기본 피처값들 (0.0 등)
                                    if col_info["dtype"] == "float":
                                        entry[name] = 0.0
                                    elif col_info["dtype"] == "int":
                                        entry[name] = 0
                                    else:
                                        entry[name] = ""

                            # If we only have entry sheets (no results), prevent polluting result tables.
                            if is_entry_only:
                                entry["ord"] = ""
                            
                            current_entries.append(entry)
                        
                        if current_entries:
                            all_dfs.append(pd.DataFrame(current_entries))
                except Exception as e:
                    logger.error(f"API 수집 실패 {date_str} {meet}: {e}")
        
        current_dt += timedelta(days=1)

    if not all_dfs:
        return {}
        
    final_df = pd.concat(all_dfs, ignore_index=True)
    
    # 날짜별로 분할하여 Dict 생성 (PartitionedDataset 규격)
    partitioned_data = {}
    for date_val, group in final_df.groupby("rcDate"):
        partitioned_data[str(date_val)] = group.reset_index(drop=True)
        
    logger.info(f"[SUCCESS] 최종 파티션 생성: {len(partitioned_data)}개 날짜 (총 {len(final_df)}건)")
    return partitioned_data


def merge_raw_results(partitioned_df: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """날짜별로 분산된 파티션 데이터를 하나로 통합합니다."""
    logger = logging.getLogger(__name__)
    if not partitioned_df:
        logger.warning("병합할 파티션 데이터가 없습니다.")
        return pd.DataFrame()
        
    # Kedro PartitionedDataset: 값이 callable(로더 함수)이므로 호출하여 실제 DataFrame 취득
    dfs = []
    for key, loader in partitioned_df.items():
        try:
            df_part = loader() if callable(loader) else loader
            dfs.append(df_part)
        except Exception as e:
            logger.warning(f"파티션 '{key}' 로드 실패, 건너맙니다: {e}")

    if not dfs:
        logger.warning("로드된 파티션이 없습니다.")
        return pd.DataFrame()

    merged_df = pd.concat(dfs, ignore_index=True)
    logger.info(f"파티션 통합 완료: {len(dfs)}개 파일 -> {len(merged_df)}건")
    return merged_df