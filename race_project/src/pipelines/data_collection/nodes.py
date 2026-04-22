import sqlite3
import logging
import requests
import pandas as pd
from typing import Dict, Any
from kedro.io import AbstractDataset
from kedro.pipeline import node

logger = logging.getLogger(__name__)

def fetch_race_data(start_date: str, end_date: str) -> pd.DataFrame:
    """API에서 레이스 데이터를 수집하여 DataFrame으로 반환"""
    url = "https://api.kra.or.kr/v1/races"
    params = {
        "date": f"{start_date}~{end_date}",
        "meet": "all",
        "status": "result"
    }
    response = requests.get(url, params=params)
    response.raise_for_status()
    data = response.json()
    return pd.DataFrame(data["races"])

def save_to_database(df: pd.DataFrame, db_path: str) -> None:
    """
    SQLite 데이터베이스에 레이스 데이터 저장
    
    안전한 리소스 관리, 트랜잭션 처리 및 오류 핸들링이 적용됨
    대용량 DataFrame의 경우 자동으로 청크 단위로 삽입
    
    Args:
        df: 저장할 레이스 결과 DataFrame
        db_path: SQLite 데이터베이스 파일 경로
    """
    if df.empty:
        logger.warning("저장할 데이터가 없습니다. 데이터베이스 작업을 건너뜁니다.")
        return

    try:
        with sqlite3.connect(db_path) as conn:
            # 외래 키 제약 조건 활성화
            conn.execute("PRAGMA foreign_keys = ON")
            
            # 대용량 데이터의 경우 1000건 단위로 분할 삽입
            chunk_size = 1000
            total_rows = len(df)
            
            df.to_sql(
                name="race_results",
                con=conn,
                if_exists="append",
                index=False,
                chunksize=chunk_size,
                method="multi"
            )
            
            logger.info(f"데이터베이스에 {total_rows}건의 레이스 데이터가 성공적으로 저장되었습니다")
            
    except sqlite3.IntegrityError as e:
        logger.error(f"데이터 무결성 오류: 중복 데이터 또는 제약 조건 위반 - {str(e)}")
        raise
    except sqlite3.OperationalError as e:
        logger.error(f"데이터베이스 작업 오류: {str(e)}")
        raise
    except Exception as e:
        logger.error(f"데이터 저장 중 예기치 않은 오류 발생: {str(e)}", exc_info=True)
        raise

# Kedro 노드 정의
fetch_node = node(
    func=fetch_race_data,
    inputs=["params:dates.start", "params:dates.end"],
    outputs="raw_race_results"
)

save_node = node(
    func=save_to_database,
    inputs=["raw_race_results", "params:database_path"],
    outputs=None
)