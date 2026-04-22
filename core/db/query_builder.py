"""
Query Builder: 데이터베이스 쿼리 빌더 모듈
"""

import json
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional


class QueryBuilder:
    """SQLite 쿼리 빌더"""

    def __init__(self, db_path: str = "db/KRA_QUAD.db"):
        self.db_path = db_path

    @contextmanager
    def _get_connection(self) -> Any:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def save_horse_master_batch(self, items: List[Dict[str, Any]]) -> None:
        """마필 마스터 정보 대량 저장"""
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO horse_master
                (hr_no, hr_name, sex, age, origin, extra_json)
                VALUES (?, ?, ?, ?, ?, ?)
            """,
                [
                    (
                        item["hr_no"],
                        item["hr_name"],
                        item.get("sex"),
                        item.get("age"),
                        item.get("origin"),
                        (json.dumps(item.get("extra")) if item.get("extra") else None)
                        if item.get("extra") is not None
                        else None,
                    )
                    for item in items
                ],
            )

    def save_human_master_batch(self, items: List[List[Any]]) -> None:
        """기수/조교사 마스터 정보 대량 저장"""
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO human_master (p_type, p_code, p_name, extra_json)
                VALUES (?, ?, ?, ?)
            """,
                items,
            )

    def save_race_header_batch(
        self, race_date: str, track: str, items: List[Dict[str, Any]]
    ) -> None:
        """경주 헤더 정보 대량 저장"""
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

    def save_race_entry_batch(
        self, race_date: str, track: str, items: List[Dict[str, Any]]
    ) -> None:
        """출전마 정보 대량 저장"""
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO race_entries
                (race_date, track_code, rc_no, chul_no, hr_no, jk_no,
                 tr_no, payload, weight, rating, extra_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        item["payload"],
                        item["weight"],
                        item.get("rating", 0),
                        (json.dumps(item.get("extra")) if item.get("extra") else None)
                        if item.get("extra") is not None
                        else None,
                    )
                    for item in items
                ],
            )

    def save_section_data_batch(
        self, race_date: str, track: str, items: List[Dict[str, Any]]
    ) -> None:
        """구간 기록 정보 대량 저장"""
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO race_section_records
                (race_date, track_code, rc_no, hr_no, s1f_ord, c1_ord,
                 c2_ord, c3_ord, c4_ord, g1f_ord, s1f_time, g1f_time, extra_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                [
                    (
                        race_date,
                        track,
                        item["rc_no"],
                        item["hr_no"],
                        item.get("s1f_ord"),
                        item.get("c1_ord"),
                        item.get("c2_ord"),
                        item.get("c3_ord"),
                        item.get("c4_ord"),
                        item.get("g1f_ord"),
                        item.get("s1f_time"),
                        item.get("g1f_time"),
                        (json.dumps(item.get("extra")) if item.get("extra") else None)
                        if item.get("extra") is not None
                        else None,
                    )
                    for item in items
                ],
            )
