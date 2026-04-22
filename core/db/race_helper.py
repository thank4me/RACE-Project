"""
Race Data Helper - 경주 데이터 처리 전용 모듈
"""

import json
import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List


class RaceDataHelper:
    """경주 데이터 처리 전용 헬퍼"""

    def __init__(self, db_path: str = "db/KRA_QUAD.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_schema()

    @contextmanager
    def _get_connection(self) -> Any:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        """경주 데이터 테이블 초기화"""
        with self._get_connection() as conn:
            # 1. 경주 환경 정보 (Header + Environment)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS races (
                    race_date TEXT, track_code TEXT, rc_no INTEGER,
                    distance INTEGER, moisture REAL, track_state TEXT,
                    weather TEXT, temp REAL,
                    extra_json TEXT, -- [Extensibility]
                    PRIMARY KEY (race_date, track_code, rc_no)
                )
            """)
            # 2. 출전 기본 정보 (Entries Baseline)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS race_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hr_no TEXT,
                    race_date TEXT,
                    track_code TEXT,
                    rc_no INTEGER,
                    chul_no INTEGER,
                    weight REAL,
                    payload REAL,
                    jk_no TEXT,
                    tr_no TEXT,
                    ord INTEGER,
                    win_odds REAL,
                    plc_odds REAL,
                    elo_rating REAL,
                    extra_json TEXT,
                    UNIQUE(race_date, track_code, rc_no, chul_no)
                )
            """)
            # 3. 능력치 피처 (Ability Features) - v28.0
            conn.execute("""
                CREATE TABLE IF NOT EXISTS entry_ability_features (
                    race_date TEXT, track_code TEXT, rc_no INTEGER, chul_no INTEGER,
                    elo_rating REAL, latent_ability REAL, uncertainty REAL,
                    early_speed_score REAL, mid_stamina_score REAL, final_sprint_score REAL,
                    pace_consistency REAL, performance_acceleration REAL,
                    competitiveness_index REAL, physical_score REAL,
                    rust_optimized_feature_1 REAL, rust_optimized_feature_2 REAL,
                    PRIMARY KEY (race_date, track_code, rc_no, chul_no)
                )
            """)
            # 4. 상성/시너지 피처 (Synergy & Context) - v28.0
            conn.execute("""
                CREATE TABLE IF NOT EXISTS entry_synergy_context (
                    race_date TEXT, track_code TEXT, rc_no INTEGER, chul_no INTEGER,
                    track_affinity REAL, synergy_intensity REAL, distance_specialization REAL,
                    rest_recovery_effect REAL, condition_adaptability REAL,
                    synergy_effect_score REAL, jk_synergy REAL, tr_synergy REAL,
                    PRIMARY KEY (race_date, track_code, rc_no, chul_no)
                )
            """)
            # 5. 랭킹/통계 피처 (Ranking & Stats) - v28.0
            conn.execute("""
                CREATE TABLE IF NOT EXISTS entry_ranking_stats (
                    race_date TEXT, track_code TEXT, rc_no INTEGER, chul_no INTEGER,
                    elo_rank REAL, weight_rank REAL, speed_rank REAL,
                    synergy_rank REAL, composite_rank REAL,
                    extra_json TEXT,
                    PRIMARY KEY (race_date, track_code, rc_no, chul_no)
                )
            """)
            # 4. 섹션 타임 (Sectional Times)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS section_times (
                    race_date TEXT, track_code TEXT, rc_no INTEGER,
                    chul_no INTEGER, s1f_time REAL, g1f_time REAL,
                    PRIMARY KEY (race_date, track_code, rc_no, chul_no),
                    FOREIGN KEY (race_date, track_code, rc_no, chul_no)
                        REFERENCES race_entries(race_date, track_code, rc_no, chul_no)
                )
            """)
            # 5. 결과 정보 (Results)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS race_results (
                    race_date TEXT, track_code TEXT, rc_no INTEGER,
                    chul_no INTEGER, ord INTEGER, finish_time REAL,
                    diff_unit REAL, s1f_ord INTEGER, g1f_ord INTEGER,
                    PRIMARY KEY (race_date, track_code, rc_no, chul_no),
                    FOREIGN KEY (race_date, track_code, rc_no, chul_no)
                        REFERENCES race_entries(race_date, track_code, rc_no, chul_no)
                )
            """)

    def save_race_header_batch(
        self, race_date: str, track: str, items: List[Dict[str, Any]]
    ) -> None:
        """[v22.10] 경주 헤더 정보 대량 저장."""
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO races
                (race_date, track_code, rc_no, distance, moisture,
                 track_state, weather, temp, extra_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                [
                    (
                        race_date,
                        track,
                        item["rc_no"],
                        item.get("distance"),
                        item.get("moisture"),
                        item.get("track_state"),
                        item.get("weather"),
                        item.get("temp"),
                        (json.dumps(item.get("extra")) if item.get("extra") else None)
                        if item.get("extra") is not None
                        else None,
                    )
                    for item in items
                ],
            )

    def save_race_header(
        self, race_date: str, track: str, rc_no: int, data: Dict[str, Any]
    ) -> None:
        data["rc_no"] = rc_no
        self.save_race_header_batch(race_date, track, [data])

    def save_race_entry_batch(
        self, race_date: str, track: str, items: List[Dict[str, Any]]
    ) -> None:
        """[v27.0] 출전마 정보 대량 저장."""
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO race_entries
                (race_date, track_code, rc_no, chul_no, hr_no, jk_no,
                 tr_no, ord, win_odds, plc_odds, weight, payload, extra_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                [
                    (
                        race_date,
                        track,
                        item["rc_no"],
                        item["chul_no"],
                        item["hr_no"],
                        item.get("jk_no"),
                        item.get("tr_no"),
                        item.get("ord", 99),
                        item.get("win_odds"),
                        item.get("plc_odds"),
                        item.get("weight") if "weight" in item else item.get("wg_hr"),
                        item.get("payload") if "payload" in item else item.get("wg_budam"),
                        (json.dumps(item.get("extra")) if item.get("extra") else None)
                        if item.get("extra") is not None
                        else None,
                    )
                    for item in items
                ],
            )

    def save_race_entry(
        self, race_date: str, track: str, rc_no: int, data: Dict[str, Any]
    ) -> None:
        data["rc_no"] = rc_no
        self.save_race_entry_batch(race_date, track, [data])

    def save_section_data_batch(
        self, race_date: str, track: str, items: List[Dict[str, Any]]
    ) -> None:
        """[v22.10] 섹션 타임 정보 대량 저장."""
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO section_times
                (race_date, track_code, rc_no, chul_no, s1f_time, g1f_time)
                VALUES (?, ?, ?, ?, ?, ?)
            """,
                [
                    (
                        race_date,
                        track,
                        item["rc_no"],
                        item["chul_no"],
                        item.get("s1f_time"),
                        item.get("g1f_time"),
                    )
                    for item in items
                ],
            )

    def save_section_data(
        self, race_date: str, track: str, rc_no: int, data: Dict[str, Any]
    ) -> None:
        data["rc_no"] = rc_no
        self.save_section_data_batch(race_date, track, [data])

    def save_race_result_batch(
        self, race_date: str, track: str, items: List[Dict[str, Any]]
    ) -> None:
        """[v22.10] 경주 결과 정보 대량 저장."""
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO race_results
                (race_date, track_code, rc_no, chul_no, ord, finish_time,
                 diff_unit, s1f_ord, g1f_ord)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                [
                    (
                        race_date,
                        track,
                        item["rc_no"],
                        item["chul_no"],
                        item.get("ord", 99),
                        item.get("finish_time"),
                        item.get("diff_unit"),
                        item.get("s1f_ord", 99),
                        item.get("g1f_ord", 99),
                    )
                    for item in items
                ],
            )

    def save_race_result(
        self, race_date: str, track: str, rc_no: int, data: Dict[str, Any]
    ) -> None:
        data["rc_no"] = rc_no
        self.save_race_result_batch(race_date, track, [data])
    def update_race_entry_features_batch(self, items: List[Dict[str, Any]]) -> None:
        """[v28.0] 출전마 파생 피처 대량 업데이트 (다중 테이블 트랜잭션)."""
        if not items:
            return
            
        with self._get_connection() as conn:
            # 1. Ability Features 업데이트
            conn.executemany("""
                INSERT OR REPLACE INTO entry_ability_features 
                (race_date, track_code, rc_no, chul_no, elo_rating, latent_ability, 
                 uncertainty, early_speed_score, mid_stamina_score, final_sprint_score, 
                 pace_consistency, performance_acceleration, competitiveness_index, physical_score,
                 rust_optimized_feature_1, rust_optimized_feature_2)
                VALUES (:race_date, :track_code, :rc_no, :chul_no, :elo_rating, :latent_ability, 
                        :uncertainty, :early_speed_score, :mid_stamina_score, :final_sprint_score, 
                        :pace_consistency, :performance_acceleration, :competitiveness_index, :physical_score,
                        :rust_optimized_feature_1, :rust_optimized_feature_2)
            """, items)
            
            # 2. Synergy Context 업데이트
            conn.executemany("""
                INSERT OR REPLACE INTO entry_synergy_context 
                (race_date, track_code, rc_no, chul_no, track_affinity, synergy_intensity, 
                 distance_specialization, rest_recovery_effect, condition_adaptability, 
                 synergy_effect_score, jk_synergy, tr_synergy)
                VALUES (:race_date, :track_code, :rc_no, :chul_no, :track_affinity, :synergy_intensity, 
                        :distance_specialization, :rest_recovery_effect, :condition_adaptability, 
                        :synergy_effect_score, :jk_synergy, :tr_synergy)
            """, items)
            
            # 3. Ranking Stats 업데이트
            conn.executemany("""
                INSERT OR REPLACE INTO entry_ranking_stats 
                (race_date, track_code, rc_no, chul_no, elo_rank, weight_rank, 
                 speed_rank, synergy_rank, composite_rank)
                VALUES (:race_date, :track_code, :rc_no, :chul_no, :elo_rank, :weight_rank, 
                        :speed_rank, :synergy_rank, :composite_rank)
            """, items)

            # 4. 메인 테이블의 elo_rating 동기화
            conn.executemany("""
                UPDATE race_entries 
                SET elo_rating = :elo_rating
                WHERE race_date = :race_date AND track_code = :track_code 
                  AND rc_no = :rc_no AND chul_no = :chul_no
            """, items)

