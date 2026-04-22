#!/usr/bin/env python3
"""
모델 훈련 테스트 스크립트
직접 실행해서 훈련 파이프라인 테스트
"""
import logging
import sys
from pathlib import Path

# 프로젝트 루트 경로 추가
repo_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root))

import pandas as pd
from race_project.modeling.train import train_model

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def test_train_model():
    logger.info("✅ 모델 훈련 테스트 시작")

    # 1. 샘플 데이터 로드 또는 테스트 데이터 생성
    db_path = repo_root / "db" / "KRA_QUAD_TEST.db"
    logger.info(f"📂 데이터베이스 경로: {db_path}")

    # 기본 파라미터 설정 (실제 기간 테스트)
    model_params = {
        "optuna_trials": 20,
        "optuna_timeout_sec": 600,
        "weight_scheme": "linear",
        "weight_half_life_days": 365,
        "train_end_date": "20251231",
        "val_end_date": "20260419"
    }

    logger.info(f"⚙️ 훈련 파라미터: {model_params}")

    # 2. 실제 DB 데이터 로드
    from core.persistence import PersistenceManager
    pm = PersistenceManager(
        base_path=Path("db"),
        archive_dir=Path("archive"),
        stages=["features"],
        track_mapping={"SEOUL": 1, "BUSAN": 2, "JEJU": 3}
    )
    
    df = pm.load_all_features()
    logger.info(f"✅ 피처 데이터 로드 완료: {len(df)} 레코드, {len(df.columns)} 컬럼")
    
    # 기간 필터링
    df = df[(df["rcDate"] >= "20250101") & (df["rcDate"] <= "20260419")]
    logger.info(f"✅ 기간 필터링 완료: 20250101 ~ 20260419 / {len(df)} 레코드")

    # 3. 모델 훈련 실행
    logger.info("🚀 모델 훈련 실행...")
    try:
        model = train_model(df, model_params)
        logger.info("✅ 모델 훈련 성공!")
        logger.info(f"🏆 최종 NDCG@4 스코어: {model.best_ndcg_score:.4f}")
        logger.info(f"📊 사용된 피처 갯수: {len(model.feature_names)}")

        # Feature Importance 출력
        logger.info("\n📈 피처 중요도 Top 10:")
        importance = sorted(
            zip(model.feature_names, model.feature_importances_),
            key=lambda x: x[1],
            reverse=True
        )
        for name, imp in importance[:10]:
            logger.info(f"   {name:<30} {imp:.2f}")

    except Exception as e:
        logger.error(f"❌ 모델 훈련 실패: {e}", exc_info=True)
        sys.exit(1)

    logger.info("\n🎉 모든 테스트 완료!")


if __name__ == "__main__":
    test_train_model()