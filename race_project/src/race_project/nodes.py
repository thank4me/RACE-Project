import logging
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
try:
    import rust_worker
except ImportError:
    rust_worker = None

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

KRA_API_Client = None
KRA_DB_Helper = None
KRAFeatureExtractor = None

MEET_CODES = ("1", "2", "3")
ORD_SENTINEL = 99


import warnings
warnings.warn(
    "nodes.py 모듈은 레거시이며 v31.0 에서 제거될 예정입니다. "
    "data/, modeling/, visualization/ 모듈을 직접 import 해 주세요.",
    DeprecationWarning,
    stacklevel=2
)

def parse_numeric(value: object) -> float:
    """Parse numeric values safely from mixed KRA payload fields."""
    if value is None:
        return 0.0
    text = str(value).strip()
    if not text:
        return 0.0
    match = re.search(r"[-+]?\d*\.?\d+", text)
    return float(match.group()) if match else 0.0


def _resolve_db_path(database_path: str | None) -> str:
    """
    Resolve the SQLite DB path consistently from repository root.

    `database_path` may be a relative path like `db/KRA_QUAD.db` (recommended in params).
    """
    if not database_path:
        database_path = "db/KRA_QUAD.db"
    p = Path(str(database_path))
    if p.is_absolute():
        return str(p)
    return str((repo_root / p).resolve())


def _normalize_track_code(value: Any) -> str:
    """
    Normalize track codes to the canonical DB representation.

    Historically the DB contains both numeric codes ("1","2","3") and Korean names.
    We standardize to names to match the majority of existing rows.
    """
    s = str(value).strip()
    mapping = {"1": "서울", "2": "부산경남", "3": "제주"}
    return mapping.get(s, s)


def _ensure_core_imports() -> None:
    global KRA_API_Client, KRA_DB_Helper, KRAFeatureExtractor
    if KRA_API_Client and KRA_DB_Helper and KRAFeatureExtractor:
        return
    if repo_root_str in sys.path:
        sys.path.remove(repo_root_str)
    sys.path.insert(0, repo_root_str)
    if "core" in sys.modules:
        del sys.modules["core"]
    from core.api_client import KRA_API_Client as _KRA_API_Client
    from core.db_helper import KRA_DB_Helper as _KRA_DB_Helper
    from core.feature_extractor import KRAFeatureExtractor as _KRAFeatureExtractor

    KRA_API_Client = _KRA_API_Client
    KRA_DB_Helper = _KRA_DB_Helper
    KRAFeatureExtractor = _KRAFeatureExtractor
from lightgbm import LGBMClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    roc_auc_score,
)
from sklearn.model_selection import GridSearchCV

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
    db_helper = KRA_DB_Helper(db_path=_resolve_db_path(database_path))

    def get_val(obj, path):
        """중첩된 객체 속성 추출 헬퍼"""
        for part in path.split('.'):
            if obj is None: return None
            if part == 'item': continue
            obj = getattr(obj, part, None)
        return obj
    
    start_str = str(start_date)
    end_str = str(end_date)
    
    # 1. DB에서 기존 데이터 확인
    existing_dates = set()
    if not force_fetch:
        try:
            with db_helper._get_connection() as conn:
                query = f"SELECT DISTINCT race_date FROM races WHERE race_date BETWEEN '{start_str}' AND '{end_str}'"
                existing_dates = set(pd.read_sql(query, conn)['race_date'].tolist())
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
                query = f"""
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
                WHERE rr.race_date BETWEEN '{start_str}' AND '{end_str}'
                  AND rr.ord != 99  -- 실격/취소 제외
                  AND (rr.finish_time IS NULL OR rr.finish_time > 0)  -- finish_time=0(무효) 제외
                """
                db_df = pd.read_sql(query, conn)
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
            logger.warning(f"파티션 '{key}' 로드 실패, 건너맕니다: {e}")

    if not dfs:
        logger.warning("로드된 파티션이 없습니다.")
        return pd.DataFrame()

    merged_df = pd.concat(dfs, ignore_index=True)
    logger.info(f"파티션 통합 완료: {len(dfs)}개 파일 -> {len(merged_df)}건")
    return merged_df

def validate_raw_data_node(df: pd.DataFrame) -> pd.DataFrame:
    """기본적인 데이터 데이터 정합성 검증"""
    if df.empty:
        raise ValueError("수집된 데이터가 비어 있습니다.")
    
    # ID 계열 컬럼 문자열 강제 변환
    id_cols = ['jkNo', 'trNo', 'hrNo']
    for col in id_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).replace('nan', '')

    logger = logging.getLogger(__name__)
    logger.info(f"검증 완료: {len(df)}건의 데이터")
    return df

def validate_ingestion_node(df: pd.DataFrame, data_schema: Dict[str, Any]) -> pd.DataFrame:
    """
    [v6.0] 설정 기반 시나리오를 따르는 정합성 검증 노드.
    """
    if df.empty:
        return df

    logger = logging.getLogger(__name__)

    # 설정파일에 정의된 모든 컬럼 순회하며 처리
    cols_config = data_schema.get("columns", [])
    
    # 1. 문자열 형변환 (ID 및 메타데이터)
    str_cols = [c["name"] for c in cols_config if c["dtype"] == "str"]
    for col in str_cols:
        if col in df.columns:
            df[col] = df[col].fillna("").astype(str).replace("nan", "")

    # 2. 필수 컬럼 및 수치형 방어 처리
    num_cols = [c["name"] for c in cols_config if c["dtype"] in ["float", "int"]]
    for col in num_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    # 3. 필수 컬럼 리스트 확보
    required_cols = [c["name"] for c in cols_config]
    
    # is_new 컬럼 불리언 보장
    if "is_new" in df.columns:
        df["is_new"] = df["is_new"].map({"True": True, "False": False, "None": False, True: True, False: False}).fillna(False)

    if rust_worker is None:
        logger.warning("rust_worker module not found. Skipping strict validation.")
        return df

    new_data = df[df.get('is_new', False) == True]
    if new_data.empty:
        logger.info("신규 수집 데이터가 없어 Rust 검증을 생략합니다.")
        return df

    json_payload = new_data.to_json(orient='records')
    result = rust_worker.validate_race_data(json_payload)
    
    logger.info(f"[RUST] 검증 결과: {result}")

    if "[FAIL]" in result or "❌" in result:
        logger.error(f"정합성 검증 실패! 시스템을 중단합니다: {result}")
        raise ValueError(f"Data Integrity Violation: {result}")

    return df

def preprocess_data(
    df: pd.DataFrame, start_date: str, end_date: str, database_path: str
) -> pd.DataFrame:
    """
    [v29.4] Feature Engineering with date filtering for performance.
    """
    _ensure_core_imports()
    logger = logging.getLogger(__name__)

    # [Performance] 파라미터로 전달된 기간만 가공 (과거 데이터 무시)
    df = df[(df["rcDate"].astype(str) >= str(start_date)) & 
            (df["rcDate"].astype(str) <= str(end_date))].copy()
    
    # [v29.5] 시계열 정렬 보장 (ELO 전이를 위해 필수)
    df = df.sort_values(["rcDate", "meet", "rcNo", "chulNo"]).reset_index(drop=True)

    if df.empty:
        logger.warning(f"  [SKIP] {start_date} ~ {end_date} 기간에 해당하는 가공할 데이터가 없습니다.")
        return df

    db_helper = KRA_DB_Helper(db_path=_resolve_db_path(database_path))
    extractor = KRAFeatureExtractor(db_helper)
    from core.elo_pacer import EloPacer
    pacer = EloPacer()
    
    logger.info(f"고급 피처 추출 및 ELO 전이 시작 (총 {len(df)}건)")

    update_items = []
    chunk_size = 500
    horse_state_cache = {}
    
    for (date, meet, rc_no), race_grp in df.groupby(["rcDate", "meet", "rcNo"]):
        try:
            meet_norm = _normalize_track_code(meet)
            all_entries_data = []
            race_rows = []
            
            for idx, row in race_grp.iterrows():
                hr_no = str(row.get("hrNo", ""))
                if hr_no not in horse_state_cache:
                    horse_state_cache[hr_no] = db_helper.get_horse_state(hr_no)
                
                states = horse_state_cache[hr_no]
                current_state = {"rating": 1500, "latent_ability": 100.0, "uncertainty": 10.0}
                if states:
                    for s in states:
                        if s["race_date"] < str(date):
                            current_state = s
                            break
                            
                race_data = {
                    "hr_no": hr_no,
                    "jk_no": str(row.get("jkNo", "")),
                    "tr_no": str(row.get("trNo", "")),
                    "race_date": str(date),
                    "track_code": str(meet_norm),
                    "rc_no": int(rc_no),
                    "chul_no": int(row.get("chulNo", 0)),
                    "weight": parse_numeric(row.get("wgHr")),
                    "payload": float(row.get("wgBudam", 55.0)),
                    "distance": int(row.get("rcDist", 1200)),
                    "moisture": parse_numeric(row.get("track")),
                    "elo_rating": float(current_state.get("rating", 1500.0)),
                    "latent_ability": float(current_state.get("latent_ability", 100.0)),
                    "uncertainty": float(current_state.get("uncertainty", 10.0))
                }
                all_entries_data.append(race_data)
                race_rows.append((idx, race_data))

            for idx, current_race_data in race_rows:
                advanced_features = extractor.build_advanced_features(
                    all_entries=all_entries_data, 
                    race_data=current_race_data
                )
                
                for feat_name, feat_val in advanced_features.items():
                    df.at[idx, feat_name] = feat_val
                
                df.at[idx, "elo_rating"] = current_race_data["elo_rating"]
                df.at[idx, "weight"] = current_race_data["weight"]

                update_item = {
                    "race_date": current_race_data["race_date"],
                    "track_code": current_race_data["track_code"],
                    "rc_no": current_race_data["rc_no"],
                    "chul_no": current_race_data["chul_no"],
                    "elo_rating": current_race_data["elo_rating"],
                    "latent_ability": current_race_data["latent_ability"],
                    "uncertainty": current_race_data["uncertainty"],
                    "early_speed_score": advanced_features.get("early_speed_score", 0.5),
                    "mid_stamina_score": advanced_features.get("mid_stamina_score", 0.5),
                    "final_sprint_score": advanced_features.get("final_sprint_score", 0.5),
                    "pace_consistency": advanced_features.get("pace_consistency", 0.5),
                    "performance_acceleration": advanced_features.get("performance_acceleration", 0.5),
                    "competitiveness_index": advanced_features.get("competitiveness_index", 0.5),
                    "physical_score": advanced_features.get("physical_score", 0.5),
                    "track_affinity": advanced_features.get("track_affinity", 0.5),
                    "synergy_intensity": advanced_features.get("synergy_intensity", 0.5),
                    "distance_specialization": advanced_features.get("distance_specialization", 0.5),
                    "rest_recovery_effect": advanced_features.get("rest_recovery_effect", 0.5),
                    "condition_adaptability": advanced_features.get("condition_adaptability", 0.5),
                    "synergy_effect_score": advanced_features.get("synergy_effect_score", 0.5),
                    "jk_synergy": advanced_features.get("jk_synergy", 0.0),
                    "tr_synergy": advanced_features.get("tr_synergy", 0.0),
                    "elo_rank": advanced_features.get("elo_rank", 0.5),
                    "weight_rank": advanced_features.get("weight_rank", 0.5),
                    "speed_rank": advanced_features.get("speed_rank", 0.5),
                    "synergy_rank": advanced_features.get("synergy_rank", 0.5),
                    "composite_rank": advanced_features.get("composite_rank", 0.5),
                    "elo_uncertainty_interaction": advanced_features.get("elo_uncertainty_interaction", 0.0),
                    "payload_weight_interaction": advanced_features.get("payload_weight_interaction", 0.0),
                    "pace_congestion_index": advanced_features.get("pace_congestion_index", 0.5),
                    "rust_optimized_feature_1": advanced_features.get("rust_optimized_feature_1", 0.0),
                    "rust_optimized_feature_2": advanced_features.get("rust_optimized_feature_2", 0.0)
                }
                update_items.append(update_item)

                if len(update_items) >= chunk_size:
                    db_helper.update_race_entry_features_batch(update_items)
                    update_items = []
            
            # [v29.5] ELO 레이팅 업데이트 (결과 데이터가 있을 경우)
            if "ord" in race_grp.columns:
                race_results_for_elo = []
                for _, row in race_grp.iterrows():
                    hr_no = str(row.get("hrNo", ""))
                    ord_val = pd.to_numeric(row.get("ord"), errors="coerce")
                    if not pd.isna(ord_val):
                        race_results_for_elo.append({
                            "hr_no": hr_no,
                            "rating": df.at[row.name, "elo_rating"],
                            "ord": int(ord_val)
                        })
                
                if len(race_results_for_elo) >= 2:
                    new_ratings = pacer.update_ratings_for_race(race_results_for_elo)
                    for hr_no, new_rating in new_ratings.items():
                        # 다음 경주 가산용 캐시 업데이트
                        db_helper.update_horse_state(
                            hr_no=hr_no,
                            race_date=str(date),
                            track_code=str(meet_norm),
                            rc_no=int(rc_no),
                            rating=int(new_rating),
                            weight=0.0, # 생략
                            payload=0.0 # 생략
                        )
                        # 현재 런타임 내 캐시도 갱신하여 다음 경주 그룹에서 사용 가능하게 함
                        horse_state_cache[hr_no] = [{"rating": new_rating, "race_date": str(date)}]

            logger.info(f"  경주 {date} {meet} {rc_no} ({len(race_grp)}두) 가공 완료")

        except Exception as e:
            logger.error(f"  경주 {date} {meet} {rc_no} 가공 중 오류: {e}")
            continue

    if update_items:
        db_helper.update_race_entry_features_batch(update_items)
        logger.info(f"최종 {len(df)}건 가공 및 DB 업데이트 완료")

    # [v8.1] 계절별 보정 피처 추가
    df["month"] = pd.to_numeric(df["rcDate"].astype(str).str[4:6], errors="coerce").fillna(1).astype(int)
    
    # 계절 정의: 봄(3-5월), 여름(6-8월), 가을(9-11월), 겨울(12-2월)
    df["spring_season"] = df["month"].between(3, 5).astype(int)
    df["summer_season"] = df["month"].between(6, 8).astype(int)
    df["autumn_season"] = df["month"].between(9, 11).astype(int)
    df["winter_season"] = df["month"].isin([12, 1, 2]).astype(int)
    
    # 더비 시즌 가중치 (봄과 가을에 경집중)
    df["derby_season_weight"] = (
        df["spring_season"] * 1.2 +  # 봄 더비 시즌
        df["autumn_season"] * 1.15 +  # 가을 더비 시즌
        df["summer_season"] * 0.9 +   # 여름 비수기
        df["winter_season"] * 0.85    # 겨울 비수기
    )
    
    # 월별 경기 집도도 반영 (경마 시즌별 특성)
    df["monthly_intensity"] = df["month"].map({
        3: 1.1, 4: 1.2, 5: 1.15,   # 봄: 경기 많음
        6: 0.9, 7: 0.85, 8: 0.9,   # 여름: 경기 적음
        9: 1.15, 10: 1.2, 11: 1.1, # 가을: 경기 많음
        12: 0.8, 1: 0.75, 2: 0.8   # 겨울: 경기 적음
    }).fillna(1.0)
    
    # 계절별 ELO 변동성 (경기 밀도에 따른 레이팅 변동)
    df["season_elo_volatility"] = (
        df["spring_season"] * 1.1 +
        df["autumn_season"] * 1.05 +
        df["summer_season"] * 0.95 +
        df["winter_season"] * 0.9
    )
    
    if "ord" in df.columns:
        ord_num = pd.to_numeric(df["ord"], errors="coerce").fillna(ORD_SENTINEL).astype(int)
        df["result"] = ord_num.apply(lambda x: max(0, 4 - x))
    else:
        df["result"] = 0

    return df

import lightgbm as lgb
import optuna

def _normalize_yyyymmdd(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    s = re.sub(r"[^0-9]", "", s)
    if len(s) != 8:
        return None
    return s


def _derive_split_points_from_data(df: pd.DataFrame) -> dict[str, str]:
    """
    Derive split points from available data when config split points are missing
    or result in empty splits.
    """
    rc = pd.to_numeric(df["rcDate"].astype(str), errors="coerce").dropna()
    if rc.empty:
        # No reliable date info; caller should fall back to a pure row split.
        return {}
    rc = rc.astype(int).sort_values()
    n = len(rc)
    # 70/15/15 style splits using quantile-like index positions.
    train_end = str(rc.iloc[max(0, min(n - 1, int(n * 0.70) - 1))])
    val_end = str(rc.iloc[max(0, min(n - 1, int(n * 0.85) - 1))])
    test_start = str(rc.iloc[max(0, min(n - 1, int(n * 0.85)))])
    return {
        "train_end_date": train_end,
        "val_end_date": val_end,
        "test_start_date": test_start,
    }


def train_model(df: pd.DataFrame, model_params: Dict[str, Any]):
    """
    [v8.0] 설정 중심(Config-Driven) LTR 학습 노드 with Walk-Forward Validation.
    """
    logger = logging.getLogger(__name__)
    
    feature_cols = [
        "elo_rating", "latent_ability", "uncertainty", 
        "early_speed_score", "mid_stamina_score", "final_sprint_score",
        "elo_uncertainty_interaction", "payload_weight_interaction", "pace_congestion_index",
        "competitiveness_index", "physical_score", "synergy_effect_score",
        "wgHr", "wgBudam", "rcDist", "gate_position_advantage",
        # [v8.1] 계절별 보정 피처
        "spring_season", "summer_season", "autumn_season", "winter_season",
        "derby_season_weight", "monthly_intensity", "season_elo_volatility"
    ]
    # 실제 존재하는 컬럼만 필터링 (컬럼 누락 방지)
    existing_features = [c for c in feature_cols if c in df.columns]
    
    if "result" not in df.columns:
        raise ValueError("모델 학습을 위한 'result' 컬럼이 데이터에 없습니다.")
    
    req_cols = ["rcDate", "meet", "rcNo"]
    if not all(c in df.columns for c in req_cols):
        raise ValueError("경주 그룹화 메타데이터 부족")
        
    df = df.sort_values(by=req_cols).reset_index(drop=True)
    
    # [v8.0] 시계열 가중치 산출 (지수형 또는 선형)
    weight_scheme = model_params.get("weight_scheme", "linear")
    half_life_days = model_params.get("weight_half_life_days", 365)
    
    df["rcDate_num"] = pd.to_numeric(df["rcDate"], errors="coerce").fillna(20220101)
    max_date = df["rcDate_num"].max()
    
    if weight_scheme == "exponential":
        # YYYYMMDD → 대략적 일수 차이 (정밀도보다 상대적 순서가 중요)
        df["days_from_end"] = (max_date - df["rcDate_num"]) / 10000 * 365
        df["sample_weight"] = np.exp(-df["days_from_end"] * np.log(2) / half_life_days)
        df["sample_weight"] = df["sample_weight"].clip(lower=0.05)  # 최소 5%
    else:
        # 기존 선형
        min_date = df["rcDate_num"].min()
        df["sample_weight"] = 0.2 + 0.8 * (df["rcDate_num"] - min_date) / max(1, (max_date - min_date))
    
    # [v8.0] Walk-Forward Validation 설정
    walk_forward_folds = model_params.get("walk_forward_folds", [])
    use_walk_forward = len(walk_forward_folds) > 0
    
    if use_walk_forward:
        logger.info("[MODEL] Walk-Forward Validation 시작...")
        fold_scores = []
        best_fold_params = None
        best_fold_score = -float('inf')
        
        for i, fold in enumerate(walk_forward_folds):
            logger.info(f"[Fold {i+1}/{len(walk_forward_folds)}] Train: <{fold['train_end']}, Val: {fold['val_start']}~{fold['val_end']}")
            
            # Fold별 데이터 분할
            df_rc = df["rcDate"].astype(str)
            train_mask = df_rc < fold["train_end"]
            val_mask = (df_rc >= fold["val_start"]) & (df_rc <= fold["val_end"])
            
            df_train = df[train_mask].copy()
            df_val = df[val_mask].copy()
            
            if df_train.empty or df_val.empty:
                logger.warning(f"Fold {i+1}: 빈 데이터셋, 건너뜁니다")
                continue
            
            X_train, y_train = df_train[existing_features], df_train["result"]
            X_val, y_val = df_val[existing_features], df_val["result"]
            w_train = df_train["sample_weight"]
            
            group_train = df_train.groupby(req_cols, sort=False).size().values
            group_val = df_val.groupby(req_cols, sort=False).size().values
            
            def objective(trial):
                params = {
                    "objective": "lambdarank",
                    "metric": "ndcg",
                    "eval_at": [1, 3, 5],
                    "n_estimators": trial.suggest_int("n_estimators", 100, 500),
                    "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
                    "num_leaves": trial.suggest_int("num_leaves", 20, 100),
                    "min_child_samples": trial.suggest_int("min_child_samples", 5, 50),
                    "subsample": trial.suggest_float("subsample", 0.5, 1.0),
                    "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 0.8),
                    "reg_alpha": trial.suggest_float("reg_alpha", 0.0, 10.0),
                    "reg_lambda": trial.suggest_float("reg_lambda", 0.0, 50.0),
                    "verbose": -1,
                    "random_state": 42
                }
                
                model = lgb.LGBMRanker(**params)
                model.fit(
                    X_train, y_train, group=group_train, sample_weight=w_train,
                    eval_set=[(X_val, y_val)], eval_group=[group_val],
                    callbacks=[lgb.early_stopping(stopping_rounds=20, verbose=False)]
                )
                valid_scores = model.best_score_.get("valid_0", {})
                ndcg_keys = [k for k in valid_scores.keys() if str(k).startswith("ndcg@")]
                if ndcg_keys:
                    def _cutoff(k: str) -> int:
                        try:
                            return int(str(k).split("@", 1)[1])
                        except Exception:
                            return -1
                    best_key = max(ndcg_keys, key=_cutoff)
                    return float(valid_scores[best_key])
                if valid_scores:
                    return float(next(iter(valid_scores.values())))
                return float("-inf")
            
            # Fold별 Optuna 탐색 (적은 trials로)
            n_trials_per_fold = max(5, model_params.get("optuna_trials", 50) // len(walk_forward_folds))
            study = optuna.create_study(direction="maximize")
            study.optimize(objective, n_trials=n_trials_per_fold, timeout=60)  # 각 fold 60초 타임아웃
            
            fold_score = study.best_value
            fold_scores.append(fold_score)
            
            logger.info(f"[Fold {i+1}] Best NDCG@4: {fold_score:.4f}")
            
            if fold_score > best_fold_score:
                best_fold_score = fold_score
                best_fold_params = study.best_params
        
        # Walk-Forward 결과 요약
        avg_score = np.mean(fold_scores)
        logger.info(f"[Walk-Forward] Average NDCG@4: {avg_score:.4f}, Best Fold: {best_fold_score:.4f}")
        
        # 최종 모델 학습 (전체 학습 데이터 + 최적 하이퍼파라미터)
        logger.info("[MODEL] 최종 모델 학습 (전체 데이터 + 최적 하이퍼파라미터)...")
        
        # 최종 학습 데이터: 모든 Walk-Fold의 train 데이터 + 마지막 val 데이터
        final_train_mask = df_rc < walk_forward_folds[-1]["val_end"]
        df_final_train = df[final_train_mask].copy()
        
        X_train, y_train = df_final_train[existing_features], df_final_train["result"]
        w_train = df_final_train["sample_weight"]
        group_train = df_final_train.groupby(req_cols, sort=False).size().values
        
        final_params = best_fold_params.copy()
        final_params.update({
            "objective": "lambdarank", 
            "metric": "ndcg", 
            "eval_at": [1, 3, 5], 
            "importance_type": "gain", 
            "verbose": -1
        })
        
        final_model = lgb.LGBMRanker(**final_params)
        final_model.fit(X_train, y_train, group=group_train, sample_weight=w_train)
        
        final_model.best_ndcg_score = best_fold_score
        final_model.feature_names = existing_features
        
        logger.info("[MODEL] Walk-Forward Training completed")
        return final_model
    
    else:
        # 기존 단일 분할 방식
        logger.info("[MODEL] 단일 분할 방식으로 학습...")
        
        # [v7.1] Config-driven time splits with strong fallback.
        cfg_train_end = _normalize_yyyymmdd(model_params.get("train_end_date"))
        cfg_val_end = _normalize_yyyymmdd(model_params.get("val_end_date"))

        derived = _derive_split_points_from_data(df)
        train_end = cfg_train_end or derived.get("train_end_date")
        val_end = cfg_val_end or derived.get("val_end_date")

        df_rc = df["rcDate"].astype(str)
        if train_end and val_end:
            train_mask = df_rc < train_end
            val_mask = (df_rc >= train_end) & (df_rc <= val_end)
            df_train = df[train_mask].copy()
            df_val = df[val_mask].copy()
        else:
            df_train = df.iloc[:0].copy()
            df_val = df.iloc[:0].copy()

        # [Defense] Ensure both train/val have data (especially for small datasets).
        if df_train.empty or df_val.empty:
            logger.warning(
                "Configured split points produced empty train/val. Falling back to row-based split."
            )
            split_idx = max(1, int(len(df) * 0.8))
            split_idx = min(split_idx, max(1, len(df) - 1))
            df_train = df.iloc[:split_idx].copy()
            df_val = df.iloc[split_idx:].copy()

        X_train, y_train = df_train[existing_features], df_train["result"]
        X_val, y_val = df_val[existing_features], df_val["result"]
        w_train = df_train["sample_weight"]
        
        group_train = df_train.groupby(req_cols, sort=False).size().values
        group_val = df_val.groupby(req_cols, sort=False).size().values

        def objective(trial):
            params = {
                "objective": "lambdarank",
                "metric": "ndcg",
                "eval_at": [1, 3, 5],
                "n_estimators": trial.suggest_int("n_estimators", 100, 500),
                "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
                "num_leaves": trial.suggest_int("num_leaves", 20, 100),
                "min_child_samples": trial.suggest_int("min_child_samples", 5, 50),
                "subsample": trial.suggest_float("subsample", 0.5, 1.0),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 0.8),
                "reg_alpha": trial.suggest_float("reg_alpha", 0.0, 10.0),
                "reg_lambda": trial.suggest_float("reg_lambda", 0.0, 50.0),
                "verbose": -1,
                "random_state": 42
            }
            
            model = lgb.LGBMRanker(**params)
            model.fit(
                X_train, y_train, group=group_train, sample_weight=w_train,
                eval_set=[(X_val, y_val)], eval_group=[group_val],
                callbacks=[lgb.early_stopping(stopping_rounds=20, verbose=False)]
            )
            valid_scores = model.best_score_.get("valid_0", {})
            ndcg_keys = [k for k in valid_scores.keys() if str(k).startswith("ndcg@")]
            if ndcg_keys:
                def _cutoff(k: str) -> int:
                    try:
                        return int(str(k).split("@", 1)[1])
                    except Exception:
                        return -1
                best_key = max(ndcg_keys, key=_cutoff)
                return float(valid_scores[best_key])
            if valid_scores:
                return float(next(iter(valid_scores.values())))
            return float("-inf")

        # [v8.0] Optuna trials 및 timeout 설정 파일에서 읽기
        n_trials = model_params.get("optuna_trials", 50)
        timeout_sec = model_params.get("optuna_timeout_sec", 600)
        
        logger.info(f"[MODEL] Optuna 기반 LTR 모델 튜닝 시작 ({n_trials} Trials, {timeout_sec}초 타임아웃)...")
        optuna.logging.set_verbosity(optuna.logging.WARNING)
        study = optuna.create_study(direction="maximize")
        study.optimize(objective, n_trials=n_trials, timeout=timeout_sec)
        
        logger.info(f"[MODEL] Best hyperparameters: {study.best_params}")
        logger.info(f"[MODEL] Best NDCG@4: {study.best_value:.4f}")

        best_params = study.best_params
        best_params.update({"objective": "lambdarank", "metric": "ndcg", "eval_at": [1, 3, 5], "importance_type": "gain", "verbose": -1})
        
        final_model = lgb.LGBMRanker(**best_params)
        final_model.fit(
            X_train, y_train, group=group_train, sample_weight=w_train,
            eval_set=[(X_val, y_val)], eval_group=[group_val],
            callbacks=[lgb.early_stopping(stopping_rounds=20, verbose=False)]
        )
        
        final_model.best_ndcg_score = study.best_value
        final_model.feature_names = existing_features
        
        logger.info("[MODEL] Training completed")
        return final_model

def evaluate_model(model, df: pd.DataFrame, model_params: Dict[str, Any]) -> dict:
    """
    [v7.1] 설정 기반 성능 평가 노드.
    """
    logger = logging.getLogger(__name__)
    
    df["rcDate_str"] = df["rcDate"].astype(str)
    test_start = _normalize_yyyymmdd(model_params.get("test_start_date"))
    if not test_start:
        test_start = _derive_split_points_from_data(df).get("test_start_date")

    target_mask = df["rcDate_str"] >= str(test_start) if test_start else pd.Series([False] * len(df), index=df.index)
    df_eval = df[target_mask].copy()
    
    if len(df_eval) == 0:
        logger.warning(
            f"Evaluation split produced no rows (test_start_date={test_start}). Falling back to using all data."
        )
        df_eval = df.copy()

    feature_cols = [
        "elo_rating", "latent_ability", "uncertainty", 
        "early_speed_score", "mid_stamina_score", "final_sprint_score",
        "elo_uncertainty_interaction", "payload_weight_interaction", "pace_congestion_index",
        "competitiveness_index", "physical_score", "synergy_effect_score",
        "wgHr", "wgBudam", "rcDist", "gate_position_advantage",
        # [v8.1] 계절별 보정 피처
        "spring_season", "summer_season", "autumn_season", "winter_season",
        "derby_season_weight", "monthly_intensity", "season_elo_volatility"
    ]
    # 모델 학습 시 사용한 existing_features와 동일해야 함
    existing_features = [c for c in feature_cols if c in df_eval.columns]
    
    X_test = df_eval[existing_features]
    df_eval["pred_score"] = model.predict(X_test)
    
    total_races = 0
    hit_chuk_top3, hit_gwon_top3, hit_bok_top3, hit_bang_top3 = 0, 0, 0, 0
    hit_quinella_main = 0
    hit_quinella_place_chuk = 0
    hit_quinella_place_gwon = 0
    hit_trio_main = 0
    upset_races = 0
    insurance_saved = 0
    
    req_cols = ["rcDate", "meet", "rcNo"]
    if not all(c in df_eval.columns for c in req_cols) or "ord" not in df_eval.columns:
        logger.warning("평가를 위한 경주 그룹 또는 ord 데이터가 없습니다.")
        return {}

    groups = df_eval.groupby(req_cols)
    for name, grp in groups:
        if len(grp) < 4: continue
        total_races += 1
        
        sorted_grp = grp.sort_values(by="pred_score", ascending=False)
        top4 = sorted_grp.head(4)
        actual_ords = pd.to_numeric(top4["ord"], errors="coerce").fillna(ORD_SENTINEL).values
        
        # 1. 개별 입상률 (Top 3)
        is_chuk_top3 = actual_ords[0] <= 3
        is_gwon_top3 = actual_ords[1] <= 3
        is_bok_top3 = actual_ords[2] <= 3
        is_bang_top3 = actual_ords[3] <= 3
        
        if is_chuk_top3: hit_chuk_top3 += 1
        if is_gwon_top3: hit_gwon_top3 += 1
        if is_bok_top3: hit_bok_top3 += 1
        if is_bang_top3: hit_bang_top3 += 1
        
        # 2. 복승 (Quinella) - 축-권 1, 2위 독식
        if (actual_ords[0] in [1, 2]) and (actual_ords[1] in [1, 2]):
            hit_quinella_main += 1
            
        # 3. 복연승 (Quinella Place) - 축-복 / 권-복 3위 내 진입
        if is_chuk_top3 and is_bok_top3: hit_quinella_place_chuk += 1
        if is_gwon_top3 and is_bok_top3: hit_quinella_place_gwon += 1
            
        # 4. 삼복승 (Trio) - 축-권-복 3위 내 독식
        if is_chuk_top3 and is_gwon_top3 and is_bok_top3:
            hit_trio_main += 1
            
        # 5. 방어 효과 (Insurance)
        # 분모: 주력(축-권-복) 중 하나라도 3착 내 진입 실패 시
        if not (is_chuk_top3 and is_gwon_top3 and is_bok_top3):
            upset_races += 1
            if is_bang_top3:
                insurance_saved += 1
                
    results = {
        "Total_Races": total_races,
        "[축] 입상률 (Top 3)": hit_chuk_top3 / max(1, total_races),
        "[권] 입상률 (Top 3)": hit_gwon_top3 / max(1, total_races),
        "[복] 입상률 (Top 3)": hit_bok_top3 / max(1, total_races),
        "[방] 입상률 (Top 3)": hit_bang_top3 / max(1, total_races),
        "복승 (축-권) 적중률": hit_quinella_main / max(1, total_races),
        "복연승 (축-복) 적중률": hit_quinella_place_chuk / max(1, total_races),
        "복연승 (권-복) 적중률": hit_quinella_place_gwon / max(1, total_races),
        "삼복승 (축-권-복) 적중률": hit_trio_main / max(1, total_races),
        "방어 효과 (Insurance)": insurance_saved / max(1, upset_races),
        "정배 실패 경주 수": upset_races
    }
    
    if hasattr(model, "best_ndcg_score"):
        results["NDCG_Score"] = model.best_ndcg_score
    
    if hasattr(model, "feature_importances_"):
        # 모델에 명시적으로 보존된 feature_names 사용
        f_names = getattr(model, "feature_names", existing_features)
        fi_df = pd.DataFrame({
            "Feature": f_names,
            "Importance": model.feature_importances_
        })
        fi_df = fi_df.sort_values(by="Importance", ascending=False)
        results["feature_importance"] = fi_df.to_dict("records")
        
    logger.info("[REPORT] 베팅 시뮬레이션 결과:")
    for k, v in results.items():
        if k == "feature_importance": continue
        if isinstance(v, float):
            logger.info(f"  - {k}: {v:.2%}")
        else:
            logger.info(f"  - {k}: {v}")
            
    return results

def visualize_results(results: dict) -> None:
    """
    [v28.0] Visualization node with Korean font support.
    """
    import matplotlib.font_manager as fm
    # Windows 한글 폰트 설정 (맑은 고딕)
    plt.rcParams['font.family'] = 'Malgun Gothic'
    plt.rcParams['axes.unicode_minus'] = False
    
    output_dir = "data/08_reporting"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
        
    metrics = {k: v for k, v in results.items() if "Count" not in k and "Races" not in k and k != "feature_importance"}
    
    plt.figure(figsize=(12, 6))
    names = [
        k.replace(" 입상률 (Top 3)", "")
        .replace(" 적중률", "")
        .replace("방어 효과 (Insurance)", "방어")
        for k in metrics.keys()
    ]
    values = list(metrics.values())

    sns.barplot(x=pd.Series(names), y=pd.Series(values), palette="mako")
    plt.title("Betting Simulation Hit Rates")
    plt.ylim(0, 1)
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "betting_metrics.png"))
    plt.close()
    
    if "feature_importance" in results:
        fi_df = pd.DataFrame(results["feature_importance"])
        plt.figure(figsize=(10, 6))
        sns.barplot(data=fi_df, x="Importance", y="Feature", palette="viridis")
        plt.title("Feature Importance in LTR Model")
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, "feature_importance.png"))
        plt.close()
    
    import json
    with open(os.path.join(output_dir, "betting_simulation.json"), "w") as f:
        json.dump(results, f, indent=4)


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
