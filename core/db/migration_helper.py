"""
Migration Helper: 데이터베이스 마이그레이션 모듈
"""

import os
import sqlite3
from contextlib import contextmanager
from typing import Any


class MigrationHelper:
    """데이터베이스 마이그레이션 헬퍼"""

    def __init__(self, db_path: str = "db/KRA_QUAD.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

    @contextmanager
    def _get_connection(self) -> Any:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except sqlite3.Error as e:
            print(f"[Error] Database operation failed: {e}")
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        """스키마 초기화"""
        with self._get_connection() as conn:
            # 1. 경주 환경 정보
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS races (
                    race_date TEXT, track_code TEXT, rc_no INTEGER,
                    distance INTEGER, moisture REAL, track_state TEXT,
                    weather TEXT, temp REAL,
                    extra_json TEXT,
                    PRIMARY KEY (race_date, track_code, rc_no)
                )
            """
            )
            # 2. 마스터 정보
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS horse_master (
                    hr_no TEXT PRIMARY KEY,
                    hr_name TEXT, sex TEXT, age INTEGER, origin TEXT,
                    extra_json TEXT
                )
            """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS human_master (
                    p_type TEXT,
                    p_code TEXT,
                    p_name TEXT,
                    extra_json TEXT,
                    PRIMARY KEY (p_type, p_code)
                )
            """
            )
            # 3. 출전 정보
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS race_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    race_date TEXT, track_code TEXT, rc_no INTEGER,
                    chul_no INTEGER, hr_no TEXT,
                    jk_no TEXT, tr_no TEXT,
                    payload REAL, weight REAL, rating INTEGER,
                    extra_json TEXT,
                    UNIQUE(race_date, track_code, rc_no, hr_no)
                )
            """
            )
            # 4. 구간 기록
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS race_section_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    race_date TEXT, track_code TEXT, rc_no INTEGER,
                    hr_no TEXT,
                    s1f_ord INTEGER, c1_ord INTEGER, c2_ord INTEGER,
                    c3_ord INTEGER, c4_ord INTEGER, g1f_ord INTEGER,
                    s1f_time REAL, g1f_time REAL,
                    extra_json TEXT,
                    UNIQUE(race_date, track_code, rc_no, hr_no)
                )
            """
            )
            # 5. 결과
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS race_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    race_date TEXT, track_code TEXT, rc_no INTEGER,
                    hr_no TEXT,
                    ord INTEGER, win_odds REAL, plc_odds REAL,
                    odds_rank INTEGER, finish_time REAL,
                    standardized_time REAL,
                    extra_json TEXT,
                    UNIQUE(race_date, track_code, rc_no, hr_no)
                )
            """
            )
            # 6. 예측
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS predictions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    race_date TEXT, track_code TEXT, rc_no INTEGER,
                    hr_name TEXT, score REAL, rank INTEGER,
                    UNIQUE(race_date, track_code, rc_no, hr_name)
                )
            """
            )
            # 7. 매니페스트
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS races_manifest (
                    race_date TEXT, track_code TEXT,
                    status TEXT,
                    collected_at TEXT,
                    PRIMARY KEY (race_date, track_code)
                )
            """
            )
            # 8. 상태
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS horse_states (
                    hr_no TEXT PRIMARY KEY,
                    latent_ability REAL DEFAULT 0.0,
                    uncertainty REAL DEFAULT 1.0,
                    elo_rating REAL DEFAULT 1500.0,
                    last_updated TEXT,
                    extra_json TEXT
                )
            """
            )
            # 9. 상태 이력
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS horse_state_history (
                    hr_no TEXT,
                    race_date TEXT,
                    latent_ability REAL,
                    uncertainty REAL,
                    elo_rating REAL,
                    PRIMARY KEY (hr_no, race_date)
                )
            """
            )
            # 인덱스
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_state_hist_date
                ON horse_state_history(race_date)
            """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_entries_rc
                ON race_entries(race_date, track_code, rc_no)
            """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_results_jk
                ON race_entries(jk_no, race_date)
            """
            )
