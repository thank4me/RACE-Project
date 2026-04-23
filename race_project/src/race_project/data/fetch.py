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
    [v31.0] Go Collector Parquet 파일 읽기 노드.
    PartitionedDataset 대응을 위해 날짜별 Dict[str, pd.DataFrame]을 반환합니다.
    """
    logger = logging.getLogger(__name__)

    start_str = str(start_date)
    end_str = str(end_date)

    # Parquet 파일 경로: data/01_raw/race_{date}_{meet}.parquet
    raw_data_dir = repo_root / "data" / "01_raw"

    all_dfs = []

    try:
        start_dt = datetime.strptime(start_str, "%Y%m%d")
        end_dt = datetime.strptime(end_str, "%Y%m%d")
    except ValueError as e:
        logger.error(f"날짜 형식 오류: {e}")
        return {}

    # Parquet 파일 읽기
    current_dt = start_dt
    while current_dt <= end_dt:
        date_str = current_dt.strftime("%Y%m%d")
        for meet in MEET_CODES:
            parquet_file = raw_data_dir / f"race_{date_str}_{meet}.parquet"
            if parquet_file.exists():
                try:
                    df = pd.read_parquet(parquet_file)
                    df['is_new'] = True
                    all_dfs.append(df)
                    logger.info(f"[PARQUET] 로드: {parquet_file.name} ({len(df)}건)")
                except Exception as e:
                    logger.warning(f"Parquet 읽기 실패 {parquet_file}: {e}")
        current_dt += timedelta(days=1)

    if not all_dfs:
        logger.warning(f"[{start_str}~{end_str}] Parquet 파일을 찾을 수 없습니다.")
        return {}

    final_df = pd.concat(all_dfs, ignore_index=True)

    # 컬럼명 매핑 (Go Parquet -> Kedro 표준)
    column_mapping = {
        'rc_date': 'rcDate',
        'rc_no': 'rcNo',
        'hr_no': 'hrNo',
        'hr_name': 'hrName',
        'wg_hr': 'wgHr',
        'rc_time': 'rcTime',
        'rc_dist': 'rcDist',
    }
    final_df = final_df.rename(columns=column_mapping)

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