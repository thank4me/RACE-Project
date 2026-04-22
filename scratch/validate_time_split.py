#!/usr/bin/env python3
"""
✅ 기간 분할 검증 스크립트
학습기간: 2022.01.01 ~ 2025.12.31
검증기간: 2026.01.01 ~ 2026.04.19
"""
import logging
import sys
from pathlib import Path

repo_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root))

import pandas as pd
from race_project.modeling.train import train_model
from race_project.modeling.evaluate import evaluate_model

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def run_validation():
    logger.info("🚀 기간 분할 정확도 검증 시작")
    logger.info("📌 학습 기간: 2022-01-01 ~ 2025-12-31")
    logger.info("📌 검증 기간: 2026-01-01 ~ 2026-04-19")

    # -------------------------------------------------------------------------
    # 🔧 파라미터 설정
    # -------------------------------------------------------------------------
    model_params = {
        # 학습 설정
        "optuna_trials": 40,
        "optuna_timeout_sec": 600,
        "weight_scheme": "exponential",
        "weight_half_life_days": 365,

        # 기간 분할 - 정확히 요청하신 날짜로 고정
        "train_end_date": "20251231",
        "val_end_date": "20251231",
        "test_start_date": "20260101",

        # Walk-Forward 끄고 단일 분할로 고정
        "walk_forward_folds": []
    }

    logger.info(f"\n⚙️ 실행 파라미터: {model_params}\n")

    # -------------------------------------------------------------------------
    # 📥 데이터 로드
    # -------------------------------------------------------------------------
    logger.info("📂 피처 데이터 로드중...")
    try:
        from core.bootstrap import initialize
        initialize()
        from core.persistence import PersistenceManager

        pm = PersistenceManager.default()
        df = pm.load_all_features()
        logger.info(f"✅ 전체 데이터 로드 완료: {len(df)} 레코드")

        # 기간 필터링
        df["rcDate_str"] = df["rcDate"].astype(str)
        df = df[(df["rcDate_str"] >= "20220101") & (df["rcDate_str"] <= "20260419")]

        logger.info(f"✅ 검증 대상 기간 데이터: {len(df)} 레코드")

    except Exception as e:
        logger.error(f"❌ 데이터 로드 실패: {e}", exc_info=True)
        sys.exit(1)

    # -------------------------------------------------------------------------
    # 🤖 모델 학습
    # -------------------------------------------------------------------------
    logger.info("\n🤖 모델 학습 시작...")
    model = train_model(df, model_params)
    logger.info("✅ 모델 학습 완료")

    # -------------------------------------------------------------------------
    # 🧪 정확도 검증
    # -------------------------------------------------------------------------
    logger.info("\n🧪 2026년 기간 검증 진행...")
    result = evaluate_model(model, df, model_params)

    logger.info("\n🎉 검증 완료!")
    return result


if __name__ == "__main__":
    run_validation()