import logging
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple, Optional

import numpy as np
import pandas as pd

# Constants
ORD_SENTINEL = 99
DEFAULT_ELO_RATING = 1500.0
DEFAULT_LATENT_ABILITY = 100.0
DEFAULT_UNCERTAINTY = 10.0
DEFAULT_PAYLOAD = 55.0
DEFAULT_DISTANCE = 1200
DEFAULT_FEATURE_SCORE = 0.5
BATCH_CHUNK_SIZE = 500

# Module initialization
repo_root = Path(__file__).resolve().parents[4]
repo_root_str = str(repo_root)

logger = logging.getLogger(__name__)


def _initialize_core_imports() -> Tuple[Any, Any, Any]:
    """Initialize core module imports safely without global state."""
    # Ensure correct import path
    if repo_root_str in sys.path:
        sys.path.remove(repo_root_str)
    sys.path.insert(0, repo_root_str)
    
    # Clear stale core module if exists
    if "core" in sys.modules:
        del sys.modules["core"]
    
    from core.db_helper import KRA_DB_Helper
    from core.feature_extractor import KRAFeatureExtractor
    from core.elo_pacer import EloPacer
    
    return KRA_DB_Helper, KRAFeatureExtractor, EloPacer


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


def _normalize_track_code(value: Any) -> str:
    """
    Normalize track codes to the canonical DB representation.
    """
    s = str(value).strip()
    mapping = {"1": "서울", "2": "부산경남", "3": "제주"}
    return mapping.get(s, s)


def preprocess_data(
    df: pd.DataFrame, start_date: str, end_date: str, database_path: str
) -> pd.DataFrame:
    """
    [v29.4] Feature Engineering with date filtering for performance.
    """
    KRA_DB_Helper, KRAFeatureExtractor, EloPacer = _initialize_core_imports()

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
    pacer = EloPacer()
    
    logger.info(f"고급 피처 추출 및 ELO 전이 시작 (총 {len(df)}건)")

    update_items = []
    chunk_size = BATCH_CHUNK_SIZE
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
                current_state = {
                    "rating": DEFAULT_ELO_RATING,
                    "latent_ability": DEFAULT_LATENT_ABILITY,
                    "uncertainty": DEFAULT_UNCERTAINTY
                }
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
                "payload": float(row.get("wgBudam", DEFAULT_PAYLOAD)),
                "distance": int(row.get("rcDist", DEFAULT_DISTANCE)),
                    "moisture": parse_numeric(row.get("track")),
                "elo_rating": float(current_state.get("rating", DEFAULT_ELO_RATING)),
                "latent_ability": float(current_state.get("latent_ability", DEFAULT_LATENT_ABILITY)),
                "uncertainty": float(current_state.get("uncertainty", DEFAULT_UNCERTAINTY))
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
                df.at[idx, "chul_no"] = current_race_data["chul_no"]
                df.at[idx, "win_odds"] = parse_numeric(row.get("winOdds", 0.0))
                df.at[idx, "plc_odds"] = parse_numeric(row.get("plcOdds", 0.0))
                df.at[idx, "rust_optimized_feature_1"] = advanced_features.get("rust_optimized_feature_1", 0.0)
                df.at[idx, "rust_optimized_feature_2"] = advanced_features.get("rust_optimized_feature_2", 0.0)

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
                        # ✅ 버그 수정: 기존 상태를 유지하면서 최신 상태를 앞에 추가 (같은 날 다음 경주에서 즉시 반영)
                        if hr_no in horse_state_cache:
                            horse_state_cache[hr_no].insert(0, {
                                "rating": new_rating,
                                "latent_ability": DEFAULT_LATENT_ABILITY,
                                "uncertainty": DEFAULT_UNCERTAINTY,
                                "race_date": str(date)
                            })
                        else:
                            horse_state_cache[hr_no] = [{
                                "rating": new_rating,
                                "latent_ability": DEFAULT_LATENT_ABILITY,
                                "uncertainty": DEFAULT_UNCERTAINTY,
                                "race_date": str(date)
                            }]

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


def parse_numeric(value: object) -> float:
    """Parse numeric values safely from mixed KRA payload fields."""
    if value is None:
        return 0.0
    text = str(value).strip()
    if not text:
        return 0.0
    match = re.search(r"[-+]?\d*\.?\d+", text)
    return float(match.group()) if match else 0.0