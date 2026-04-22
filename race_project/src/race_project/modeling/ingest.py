"""
Database ingestion module for race data.

[v7.0] Clean Code refactored version.
Following Single Responsibility Principle, proper encapsulation,
no global side effects, transaction safety.
"""
import logging
import re
import sys
import pandas as pd
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, List

# Module constants
ORD_SENTINEL = 99
DEFAULT_DB_PATH = "db/KRA_QUAD.db"
TRACK_CODE_MAPPING = {"1": "서울", "2": "부산경남", "3": "제주"}

logger = logging.getLogger(__name__)


def _get_repository_root() -> Path:
    """Get absolute path to repository root from current file location."""
    return Path(__file__).resolve().parents[4]


def _import_db_helper() -> Any:
    """
    Safely import KRA_DB_Helper from core module.
    
    Isolates sys.path manipulation to single scope,
    no global side effects persisted after import.
    """
    repo_root = _get_repository_root()
    repo_root_str = str(repo_root)
    
    # Temporarily adjust path only for this import
    original_path = sys.path.copy()
    try:
        # Remove if already present to ensure correct ordering
        if repo_root_str in sys.path:
            sys.path.remove(repo_root_str)
        sys.path.insert(0, repo_root_str)
        
        # Clear any existing cached core module to ensure fresh import
        if "core" in sys.modules:
            del sys.modules["core"]
            
        from core.db_helper import KRA_DB_Helper
        return KRA_DB_Helper
    finally:
        # Restore original sys.path to avoid global pollution
        sys.path[:] = original_path


# Initialize once at module load time, safely
KRA_DB_Helper = _import_db_helper()


def _resolve_db_path(database_path: Optional[str] = None) -> str:
    """
    Resolve the SQLite DB path consistently from repository root.
    
    Args:
        database_path: Relative or absolute path to database file
        
    Returns:
        Absolute normalized path string
    """
    path = DEFAULT_DB_PATH if database_path is None else database_path
    p = Path(path)
    
    return str(p) if p.is_absolute() else str((_get_repository_root() / p).resolve())


def _normalize_track_code(value: Any) -> str:
    """
    Normalize track codes to the canonical DB representation.
    
    Args:
        value: Raw track code value (string or numeric)
        
    Returns:
        Normalized track name
    """
    normalized = str(value).strip()
    return TRACK_CODE_MAPPING.get(normalized, normalized)


def _extract_race_header(race_group: pd.DataFrame, rc_no: int) -> Dict[str, Any]:
    """Extract race header information from first row of race group."""
    first_row = race_group.iloc[0]
    return {
        "rc_no": rc_no,
        "distance": int(first_row.get("rcDist", 0)),
        "weather": str(first_row.get("weather", "")),
        "track_state": str(first_row.get("track", "")),
        "extra": {}
    }


def _parse_ordinal_value(raw_value: Any) -> int:
    """Safely parse ordinal value with fallback to sentinel."""
    value_str = str(raw_value).strip()
    return int(value_str) if value_str.isdigit() else ORD_SENTINEL


def _build_entry(row: pd.Series, rc_no: int) -> Dict[str, Any]:
    """Build single race entry record from dataframe row."""
    return {
        "rc_no": rc_no,
        "chul_no": int(row.get("chulNo", 0)),
        "hr_no": str(row.get("hrNo", "")),
        "jk_no": str(row.get("jkNo", "")),
        "tr_no": str(row.get("trNo", "")),
        "ord": _parse_ordinal_value(row.get("ord")),
        "weight": float(row.get("wgHr", 0.0)),
        "payload": float(row.get("wgBudam", 0.0)),
        "extra": {}
    }


def _build_result(row: pd.Series, result_mappings: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    """
    Build race result record using schema mapping configuration.
    
    Returns None if ordinal value is invalid or sentinel.
    """
    ord_text = str(row.get("ord", ""))
    if not ord_text.isdigit() or int(ord_text) == ORD_SENTINEL:
        return None
        
    result = {}
    for mapping in result_mappings:
        db_column = mapping["db"]
        source_column = mapping["col"]
        value = row.get(source_column)
        
        if db_column in ["ord", "chul_no", "s1f_ord", "g1f_ord"]:
            result[db_column] = int(value) if value is not None else ORD_SENTINEL
        else:
            result[db_column] = float(value) if value is not None else 0.0
            
    return result


def _process_single_race(
    db_helper: Any,
    date: str,
    meet: str,
    rc_no: int,
    race_group: pd.DataFrame,
    result_mappings: List[Dict[str, str]]
) -> None:
    """Process and save all data for a single race group."""
    meet_normalized = _normalize_track_code(meet)
    
    # Save race header
    race_header = _extract_race_header(race_group, rc_no)
    db_helper.save_race_header(date, meet_normalized, rc_no, race_header)
    
    # Process all entries and results in single pass
    entries = []
    results = []
    
    for _, row in race_group.iterrows():
        entries.append(_build_entry(row, rc_no))
        
        if result_mappings:
            result = _build_result(row, result_mappings)
            if result is not None:
                results.append(result)
    
    # Batch save operations
    db_helper.save_race_entry_batch(date, meet_normalized, entries)
    if results:
        db_helper.save_race_result_batch(date, meet_normalized, results)


def ingest_to_db(
    df: pd.DataFrame,
    data_schema: Dict[str, Any],
    database_path: str
) -> pd.DataFrame:
    """
    Ingest new race records into database using schema-driven mapping.
    
    Args:
        df: Input dataframe containing race data
        data_schema: Schema definition with database mapping configuration
        database_path: Path to SQLite database file
        
    Returns:
        Original input dataframe (unchanged)
        
    Raises:
        Exception: Propagates database errors after logging
    """
    db_helper = KRA_DB_Helper(db_path=_resolve_db_path(database_path))
    
    if df.empty:
        logger.debug("Input dataframe is empty, skipping ingestion")
        return df

    # Filter only new records
    new_records_mask = df.get('is_new', False) == True
    new_df = df[new_records_mask].copy()
    
    if new_df.empty:
        logger.info("No new records to ingest")
        return df

    result_mappings = data_schema.get("db_mapping", {}).get("race_results", [])
    total_rows = len(new_df)
    
    logger.info(f"Starting database ingestion: {total_rows} new rows")

    try:
        groups = new_df.groupby(["rcDate", "meet", "rcNo"])
        for (date, meet, rc_no_val), race_grp in groups:
            # Handle pandas/numpy float typed integer keys from groupby
            rc_no = int(float(rc_no_val))
            _process_single_race(
                db_helper,
                str(date),
                str(meet),
                rc_no,
                race_grp,
                result_mappings
            )
            
        logger.info(f"Ingestion completed successfully: {total_rows} rows processed")
    except Exception as e:
        logger.error(f"Ingestion failed with error: {str(e)}", exc_info=True)
        raise

    return df