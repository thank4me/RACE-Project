"""
Stats Helper - 통계 및 역사 데이터 처리 전용 모듈
"""

import json
import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional


class StatsHelper:
    """통계 및 역사 데이터 처리 전용 헬퍼"""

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
        """통계 데이터 테이블 초기화"""
        with self._get_connection() as conn:
            # 7. 매니페스트 (Manifest)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS manifest (
                    race_date TEXT, track_code TEXT, rc_no INTEGER,
                    status TEXT, -- 'PENDING', 'COMPLETE', 'ERROR'
                    error_msg TEXT,
                    PRIMARY KEY (race_date, track_code, rc_no)
                )
            """)
            # 8. 말 상태 추적 (Horse State)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS horse_state (
                    hr_no TEXT, race_date TEXT, track_code TEXT, rc_no INTEGER,
                    rating INTEGER, weight REAL, payload REAL,
                    PRIMARY KEY (hr_no, race_date, track_code, rc_no)
                )
            """)

    def has_race_data(self, race_date: str, track_code: str, rc_no: int) -> bool:
        """[v22.10] 경주 데이터 존재 여부 확인."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT COUNT(*) as cnt
                FROM race_results
                WHERE race_date = ? AND track_code = ? AND rc_no = ?
            """,
                (race_date, track_code, rc_no),
            )
            return cursor.fetchone()["cnt"] > 0

    def get_manifest_status(self, race_date: str, track_code: str, rc_no: int) -> str:
        """[v22.10] 매니페스트 상태 조회."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT status FROM manifest
                WHERE race_date = ? AND track_code = ? AND rc_no = ?
            """,
                (race_date, track_code, rc_no),
            )
            result = cursor.fetchone()
            return result["status"] if result else "PENDING"

    def update_manifest(
        self, race_date: str, track_code: str, rc_no: int, status: str, error_msg: str = ""
    ) -> None:
        """[v22.10] 매니페스트 상태 업데이트."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO manifest
                (race_date, track_code, rc_no, status, error_msg)
                VALUES (?, ?, ?, ?, ?)
            """,
                (race_date, track_code, rc_no, status, error_msg),
            )

    def get_last_race_entry(self, hr_no: str) -> Optional[Dict[str, Any]]:
        """[v22.10] 말의 마지막 출전 정보 조회."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT race_date, track_code, rc_no, chul_no
                FROM race_entries
                WHERE hr_no = ?
                ORDER BY race_date DESC, track_code DESC, rc_no DESC
                LIMIT 1
            """,
                (hr_no,),
            )
            result = cursor.fetchone()
            return dict(result) if result else None

    def get_avg_finish_time(self, distance: int, track_code: str) -> float:
        """[v22.10] 거리별 평균 완주 시간 조회."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT AVG(finish_time) as avg_time
                FROM race_results r
                JOIN races rc ON r.race_date = rc.race_date
                    AND r.track_code = rc.track_code
                    AND r.rc_no = rc.rc_no
                WHERE rc.distance = ? AND rc.track_code = ?
                    AND r.ord = 1
            """,
                (distance, track_code),
            )
            result = cursor.fetchone()
            return result["avg_time"] if result and result["avg_time"] else 0.0

    def get_horse_state(self, hr_no: str) -> List[Dict[str, Any]]:
        """[v22.10] 말의 상태 이력 조회."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT race_date, track_code, rc_no, rating, weight, payload
                FROM horse_state
                WHERE hr_no = ?
                ORDER BY race_date DESC, track_code DESC, rc_no DESC
            """,
                (hr_no,),
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_horse_state_at(
        self, hr_no: str, race_date: str, track_code: str, rc_no: int
    ) -> Optional[Dict[str, Any]]:
        """[v22.10] 특정 경주에서의 말 상태 조회."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT rating, weight, payload
                FROM horse_state
                WHERE hr_no = ? AND race_date = ?
                    AND track_code = ? AND rc_no = ?
            """,
                (hr_no, race_date, track_code, rc_no),
            )
            result = cursor.fetchone()
            return dict(result) if result else None

    def get_historical_results(
        self,
        hr_no: str,
        limit: int = 5,
        track_filter: Optional[str] = None,
        distance_filter: Optional[int] = None,
        target_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """[v22.10] 말의 역사적 경주 결과 조회."""
        with self._get_connection() as conn:
            query = """
                SELECT
                    r.race_date, r.track_code, r.rc_no, r.distance,
                    e.chul_no, res.ord, res.finish_time, res.diff_unit,
                    res.s1f_ord, res.g1f_ord,
                    e.win_odds, e.plc_odds, e.weight AS wg_hr, e.payload AS wg_budam
                FROM race_entries e
                JOIN races r
                    ON e.race_date = r.race_date
                    AND e.track_code = r.track_code
                    AND e.rc_no = r.rc_no
                JOIN race_results res
                    ON e.race_date = res.race_date
                    AND e.track_code = res.track_code
                    AND e.rc_no = res.rc_no
                    AND e.chul_no = res.chul_no
                WHERE e.hr_no = ?
            """
            params = [hr_no]

            if target_date:
                query += " AND r.race_date < ?"
                params.append(target_date)

            if track_filter:
                query += " AND r.track_code = ?"
                params.append(track_filter)
            if distance_filter:
                query += " AND r.distance = ?"
                params.append(distance_filter)

            query += (
                " ORDER BY r.race_date DESC, r.track_code DESC, r.rc_no DESC LIMIT ?"
            )
            params.append(limit)

            cursor = conn.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def update_horse_state(
        self,
        hr_no: str,
        race_date: str,
        track_code: str,
        rc_no: int,
        rating: int,
        weight: float,
        payload: float,
    ) -> None:
        """[v22.10] 말 상태 업데이트."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO horse_state
                (hr_no, race_date, track_code, rc_no, rating, weight, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
                (hr_no, race_date, track_code, rc_no, rating, weight, payload),
            )
