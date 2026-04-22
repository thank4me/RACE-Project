"""
Master Data Helper - 마스터 데이터 처리 전용 모듈
"""

import json
import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional


class MasterDataHelper:
    """마스터 데이터(말, 기수, 조교사) 처리 전용 헬퍼"""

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
        """마스터 데이터 테이블 초기화"""
        with self._get_connection() as conn:
            # 마스터 정보 (Horse & Human)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS horse_master (
                    hr_no TEXT PRIMARY KEY,
                    hr_name TEXT, sex TEXT, age INTEGER, origin TEXT,
                    extra_json TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS human_master (
                    p_type TEXT, -- 'JK' (Jockey) or 'TR' (Trainer)
                    p_code TEXT, p_name TEXT, extra_json TEXT,
                    PRIMARY KEY (p_type, p_code)
                )
            """)

    def save_horse_master_batch(self, items: List[Dict[str, Any]]) -> None:
        """[v22.10] 마필 마스터 정보 대량 저장."""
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

    def save_horse_master(self, data: Dict[str, Any]) -> None:
        self.save_horse_master_batch([data])

    def save_human_master_batch(self, items: List[List[Any]]) -> None:
        """[v22.10] 기수/조교사 마스터 정보 대량 저장."""
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO human_master (p_type, p_code, p_name, extra_json)
                VALUES (?, ?, ?, ?)
            """,
                items,
            )

    def save_human_master(
        self,
        p_type: str,
        p_code: str,
        p_name: str,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.save_human_master_batch(
            [
                [
                    p_type,
                    p_code,
                    p_name,
                    (json.dumps(extra) if extra else None)
                    if extra is not None
                    else None,
                ]
            ]
        )
