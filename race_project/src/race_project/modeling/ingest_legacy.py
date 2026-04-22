import logging
import re
import sys
import pandas as pd
from pathlib import Path
from typing import Any, Dict

# Ensure shared top-level modules (core/) are importable
repo_root = Path(__file__).resolve().parents[4]
repo_root_str = str(repo_root)
if repo_root_str in sys.path:
    sys.path.remove(repo_root_str)
sys.path.insert(0, repo_root_str)
core_module = sys.modules.get("core")
if core_module is not None:
    core_file = str(getattr(core_module, "__file__", ""))
    if "race_project\\core" in core_file.lower().replace("/", "\\"):
        del sys.modules["core"]

KRA_DB_Helper = None
ORD_SENTINEL = 99


def _ensure_core_imports() -> None:
    global KRA_DB_Helper
    if KRA_DB_Helper:
        return
    if repo_root_str in sys.path:
        sys.path.remove(repo_root_str)
    sys.path.insert(0, repo_root_str)
    if "core" in sys.modules:
        del sys.modules["core"]
    from core.db_helper import KRA_DB_Helper as _KRA_DB_Helper
    KRA_DB_Helper = _KRA_DB_Helper


def _resolve_db_path(database_path: str | None) -> str:
    """
    Resolve the SQLite DB path consistently from repository root.
    """
    if not database_path:
        database_path = "db/KRA_QUAD.db"
    p = Path(str(database_path))
    if p.is_absolute():
        return str(p)
    return str((repo_root / p).resolve())


def ingest_to_db(
    df: pd.DataFrame, data_schema: Dict[str, Any], database_path: str
) -> pd.DataFrame:
    """
    [v6.0] 설정 기반 유연한 DB 적재 노드.
    """
    _ensure_core_imports()
    logger = logging.getLogger(__name__)
    db_helper = KRA_DB_Helper(db_path=_resolve_db_path(database_path))
    
    if df.empty:
        return df

    new_df = df[df.get('is_new', False) == True].copy()
    if new_df.empty:
        logger.info("적재할 신규 데이터가 없습니다.")
        return df

    db_map = data_schema.get("db_mapping", {})
    logger.info(f"[DB] Ingestion start (config-driven): {len(new_df)} rows")

    try:
        groups = new_df.groupby(["rcDate", "meet", "rcNo"])
        for (date, meet, rc_no_val), race_grp in groups:
            first_row = race_grp.iloc[0]
            rc_no_val = int(rc_no_val)
            meet_norm = _normalize_track_code(meet)
            
            # 1. Header(Race) 정보
            race_header = {
                "rc_no": rc_no_val,
                "distance": int(first_row.get("rcDist", 0)),
                "weather": str(first_row.get("weather", "")),
                "track_state": str(first_row.get("track", "")),
                "extra": {}
            }
            db_helper.save_race_header(str(date), str(meet_norm), rc_no_val, race_header)

            # 2. Entries 및 Results 구축 (Dynamic Mapping)
            entries = []
            results = []
            
            for _, row in race_grp.iterrows():
                # Entry Baseline
                entry = {
                    "rc_no": rc_no_val,
                    "chul_no": int(row.get("chulNo", 0)),
                    "hr_no": str(row.get("hrNo", "")),
                    "jk_no": str(row.get("jkNo", "")),
                    "tr_no": str(row.get("trNo", "")),
                    "ord": int(row.get("ord", ORD_SENTINEL)) if str(row.get("ord", "")).isdigit() else ORD_SENTINEL,
                    "weight": float(row.get("wgHr", 0.0)),
                    "payload": float(row.get("wgBudam", 0.0)),
                    "extra": {}
                }
                entries.append(entry)
                
                # Results (from mapping)
                res_config = db_map.get("race_results", [])
                ord_text = str(row.get("ord", ""))
                has_valid_ord = ord_text.isdigit() and int(ord_text) != ORD_SENTINEL
                if res_config and has_valid_ord:
                    res = {}
                    for m in res_config:
                        val = row.get(m["col"])
                        # 캐스팅 (간소화)
                        if m["db"] in ["ord", "chul_no", "s1f_ord", "g1f_ord"]:
                            res[m["db"]] = int(val) if val else ORD_SENTINEL
                        else:
                            res[m["db"]] = float(val) if val else 0.0
                    results.append(res)
            
            db_helper.save_race_entry_batch(str(date), str(meet_norm), entries)
            if results:
                db_helper.save_race_result_batch(str(date), str(meet_norm), results)
            
        logger.info(f"[DB] Ingestion completed: {len(new_df)} rows")
    except Exception as e:
        logger.error(f"[DB] Ingestion failed: {e}")
        raise e
    
    return df


def _normalize_track_code(value: Any) -> str:
    """
    Normalize track codes to the canonical DB representation.
    """
    s = str(value).strip()
    mapping = {"1": "서울", "2": "부산경남", "3": "제주"}
    return mapping.get(s, s)