import logging
import re
from typing import Any, Dict, List, Optional

import pandas as pd

try:
    import rust_worker
except ImportError:
    rust_worker = None


logger = logging.getLogger(__name__)

# Constants
ID_COLUMNS: List[str] = ['jkNo', 'trNo', 'hrNo']
BOOLEAN_MAPPING: Dict[Any, bool] = {
    "True": True, "False": False, "None": False,
    True: True, False: False, 1: True, 0: False
}
RUST_VALIDATION_FAILURE_MARKERS: List[str] = ["[FAIL]", "❌"]


def validate_raw_data_node(df: pd.DataFrame) -> pd.DataFrame:
    """기본적인 데이터 정합성 검증"""
    if df.empty:
        raise ValueError("수집된 데이터가 비어 있습니다.")
    
    result = df.copy()
    
    # ID 계열 컬럼 문자열 강제 변환
    for col in ID_COLUMNS:
        if col in result.columns:
            result[col] = result[col].astype(str).replace('nan', '')

    logger.info(f"검증 완료: {len(result)}건의 데이터")
    return result


def validate_ingestion_node(df: pd.DataFrame, data_schema: Dict[str, Any]) -> pd.DataFrame:
    """
    [v6.0] 설정 기반 시나리오를 따르는 정합성 검증 노드.
    """
    if df.empty:
        return df

    result = df.copy()
    cols_config = data_schema.get("columns", [])

    _apply_string_conversion(result, cols_config)
    _apply_numeric_conversion(result, cols_config)
    _ensure_boolean_column(result, "is_new")
    
    if rust_worker is None:
        logger.warning("rust_worker module not found. Skipping strict validation.")
        return result

    return _run_rust_validation(result)


def _apply_string_conversion(df: pd.DataFrame, cols_config: List[Dict[str, Any]]) -> None:
    """문자열 타입 컬럼 일괄 처리 (내부 헬퍼)"""
    str_cols = [c["name"] for c in cols_config if c["dtype"] == "str"]
    for col in str_cols:
        if col in df.columns:
            df[col] = df[col].fillna("").astype(str).replace("nan", "")


def _apply_numeric_conversion(df: pd.DataFrame, cols_config: List[Dict[str, Any]]) -> None:
    """수치형 컬럼 방어적 형변환 (내부 헬퍼)"""
    num_cols = [c["name"] for c in cols_config if c["dtype"] in ["float", "int"]]
    for col in num_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)


def _ensure_boolean_column(df: pd.DataFrame, column_name: str) -> None:
    """불리언 컬럼 타입 안정성 보장 (내부 헬퍼)"""
    if column_name in df.columns:
        df[column_name] = df[column_name].map(BOOLEAN_MAPPING).fillna(False)


def _run_rust_validation(df: pd.DataFrame) -> pd.DataFrame:
    """Rust 기반 엄격 검증 실행 (내부 헬퍼)"""
    new_data = df[df.get('is_new', False) == True]
    
    if new_data.empty:
        logger.info("신규 수집 데이터가 없어 Rust 검증을 생략합니다.")
        return df

    try:
        json_payload = new_data.to_json(orient='records')
        result = rust_worker.validate_race_data(json_payload)
        
        logger.info(f"[RUST] 검증 결과: {result}")

        if any(marker in result for marker in RUST_VALIDATION_FAILURE_MARKERS):
            logger.error(f"정합성 검증 실패! 시스템을 중단합니다: {result}")
            raise ValueError(f"Data Integrity Violation: {result}")
        else:
            logger.info(f"Rust 정합성 검증 통과: {result}")
            
    except Exception as ex:
        logger.exception("Rust 검증 모듈 호출 중 오류 발생")
        raise RuntimeError("Validation engine failure") from ex

    return df
