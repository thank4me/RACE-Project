"""
Prediction Helper - 예측 및 백테스트 데이터 처리 전용 모듈
"""

import json
import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional


class PredictionHelper:
    """예측 및 백테스트 데이터 처리 전용 헬퍼"""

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
        """예측 데이터 테이블 초기화"""
        with self._get_connection() as conn:
            # 6. 예측 데이터 (Predictions)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS predictions (
                    race_date TEXT, track_code TEXT, rc_no INTEGER,
                    chul_no INTEGER, model_version TEXT,
                    pred_ord INTEGER, pred_time REAL,
                    pred_confidence REAL, extra_json TEXT,
                    PRIMARY KEY (race_date, track_code, rc_no, chul_no, model_version),
                    FOREIGN KEY (race_date, track_code, rc_no, chul_no)
                        REFERENCES race_entries(race_date, track_code, rc_no, chul_no)
                )
            """)

    def save_prediction(
        self,
        race_date: str,
        track: str,
        rc_no: int,
        chul_no: int,
        model_version: str,
        pred_ord: int,
        pred_time: float,
        pred_confidence: float,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        """[v22.10] 예측 결과 저장."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO predictions
                (race_date, track_code, rc_no, chul_no, model_version,
                 pred_ord, pred_time, pred_confidence, extra_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    race_date,
                    track,
                    rc_no,
                    chul_no,
                    model_version,
                    pred_ord,
                    pred_time,
                    pred_confidence,
                    (json.dumps(extra) if extra else None)
                    if extra is not None
                    else None,
                ),
            )

    def get_entries_for_backtest(
        self, race_date: str, track: str, rc_no: int
    ) -> List[Dict[str, Any]]:
        """[v22.10] 백테스트용 출전 정보 조회."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT
                    e.chul_no, e.hr_no, e.jk_no, e.tr_no,
                    e.ord, e.win_odds, e.plc_odds,
                    e.wg_hr, e.wg_budam,
                    r.distance, r.moisture, r.track_state
                FROM race_entries e
                JOIN races r
                    ON e.race_date = r.race_date
                    AND e.track_code = r.track_code
                    AND e.rc_no = r.rc_no
                WHERE e.race_date = ? AND e.track_code = ? AND e.rc_no = ?
                ORDER BY e.chul_no
            """,
                (race_date, track, rc_no),
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_actual_result(
        self, race_date: str, track: str, rc_no: int
    ) -> List[Dict[str, Any]]:
        """[v22.10] 실제 결과 조회."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT chul_no, ord, finish_time, diff_unit
                FROM race_results
                WHERE race_date = ? AND track_code = ? AND rc_no = ?
                ORDER BY chul_no
            """,
                (race_date, track, rc_no),
            )
            return [dict(row) for row in cursor.fetchall()]
