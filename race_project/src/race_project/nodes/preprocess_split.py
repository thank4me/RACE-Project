"""
✅ Physical Decoupling 구현 노드

데이터를 가공한 후 학습용과 검증용으로 물리적 파일을 완전히 분리합니다.
Data Leakage를 원천 차단하고 학습/검증 자원을 완전히 분리합니다.
"""
import logging
import pandas as pd
from typing import Tuple

logger = logging.getLogger(__name__)

try:
    import rust_worker
    RUST_AVAILABLE = True
except ImportError:
    RUST_AVAILABLE = False
    logger.warning("Rust Worker를 로드할 수 없습니다. Python 기본 모드로 동작합니다.")


def preprocess_and_split_node(races_df: pd.DataFrame, split_date: str) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Physical Decoupling 구현 노드
    
    Steps:
    1. Temporal Integrity 보장: 날짜/경주번호 정렬 강제
    2. Rust Batch 가속 전처리 실행
    3. 학습/검증 데이터 물리적 분리
    
    Args:
        races_df: 원본 경주 데이터 프레임
        split_date: 학습/검증 분리 기준 날짜 (YYYYMMDD)
        
    Returns:
        train_set: 학습용 데이터셋
        test_set: 검증용 데이터셋
    """
    logger.info("[PREPROCESS] Physical Decoupling 전처리 시작")

    # ✅ 1. Temporal Integrity 무결성: 날짜 기준 정렬 강제
    races_df = races_df.sort_values(['rcDate', 'meet', 'rcNo']).reset_index(drop=True)

    # ✅ 2. Rust Batch 가속 전처리 실행
    if RUST_AVAILABLE:
        extractor = rust_worker.RaceFeatureExtractor()
        race_dicts = races_df.to_dict('records')
        processed_list = extractor.process_batch(race_dicts)
        processed_df = pd.DataFrame(processed_list)
        
        # 원본 컬럼 유지 및 Rust 추출 피처 병합
        races_df = races_df.reset_index(drop=True)
        processed_df = processed_df.reset_index(drop=True)
        
        # Rust 결과를 원본 데이터프레임에 추가
        for col in processed_df.columns:
            races_df[col] = processed_df[col]
            
        processed_df = races_df
    else:
        logger.warning("[PREPROCESS] Rust 가속 비활성화, Python 모드로 처리합니다")
        processed_df = races_df.copy()

    # [v8.2] result 컬럼이 이미 존재하면(preprocess.py에서 LambdaRank 레이블 생성됨) 덮어쓰지 않음
    if 'result' not in processed_df.columns:
        if 'ord' in processed_df.columns:
            processed_df['result'] = pd.to_numeric(processed_df['ord'], errors='coerce').fillna(99).astype(int)
            # LightGBM label 오류 필터링: 99, 0, 31 초과 값 제거
            invalid_count = len(processed_df[(processed_df['result'] > 30) | (processed_df['result'] < 1)])
            if invalid_count > 0:
                logger.info(f"[PREPROCESS] invalid ord 필터링: {invalid_count}건 제거")
            processed_df = processed_df[(processed_df['result'] >= 1) & (processed_df['result'] <= 30)].reset_index(drop=True)
        else:
            logger.warning("ord 컬럼이 존재하지 않습니다. 기본값 0으로 설정합니다")
            processed_df['result'] = 0
    else:
        logger.info(f"[PREPROCESS] 기존 LambdaRank 레이블(result) 유지: {processed_df['result'].nunique()}개 고유값")

    # ✅ 3. 학습/검증 데이터 물리적 분리 (Data Leakage 원천 차단)
    split_date_str = str(split_date)
    train_set = processed_df[processed_df['rcDate'] < split_date_str].reset_index(drop=True)
    test_set = processed_df[processed_df['rcDate'] >= split_date_str].reset_index(drop=True)

    logger.info(f"[PREPROCESS] 분리 완료: 학습 {len(train_set):,}건 / 검증 {len(test_set):,}건")

    return train_set, test_set