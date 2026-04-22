import logging
import os
from typing import Any, Dict, List

import joblib
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from core.db_helper import KRA_DB_Helper
from core.kalman_filter import HorseKalmanFilter
from core.kelly_optimizer import KellyOptimizer
from core.predict_engine import GroupNormalizer

# 로깅 설정
logger = logging.getLogger(__name__)

app = FastAPI(title="KRA Quant Engine v7.8 API", version="0.7.8")


class RaceDataItem(BaseModel):
    hrNo: str
    hrName: str
    wgHr: float = 450.0
    wgBudam: float = 55.0
    winOdds: float


class PredictionRequest(BaseModel):
    race_data: List[RaceDataItem]


def get_db():
    """데이터베이스 의존성 주입"""
    return KRA_DB_Helper()


def get_kalman_filter():
    """칼만 필터 의존성 주입"""
    return HorseKalmanFilter()


def get_kelly_optimizer():
    """켈리 최적화기 의존성 주입"""
    return KellyOptimizer()


def get_normalizer():
    """정규화기 의존성 주입"""
    return GroupNormalizer()


def get_model():
    """모델 로딩 의존성 주입"""
    model_path = "models/lgbm_ranker.pkl"
    if not os.path.exists(model_path):
        logger.error(f"Model file not found at {model_path}")
        return None
    try:
        model = joblib.load(model_path)
        logger.info(f"Model loaded successfully from {model_path}")
        return model
    except Exception as e:
        logger.error(f"Failed to load model: {e}")
        return None


def _preprocess_race_data(
    race_data: List[RaceDataItem], db: KRA_DB_Helper
) -> tuple[List[List[float]], List[Dict[str, Any]]]:
    """경주 데이터 전처리 및 특징량 추출"""
    X_data = []
    metadata = []

    for item in race_data:
        hr_no = item.hrNo
        if not hr_no:
            logger.warning("Empty horse number encountered")
            continue

        # DB에서 최신 마필 상태 조회
        state = db.get_horse_state(hr_no)
        if not state:
            logger.warning(f"Horse state not found for hr_no: {hr_no}")
            continue

        # 특징량 추출
        feat = [
            float(item.wgHr),
            float(item.wgBudam),
            state["elo_rating"],
            state["latent_ability"],
            state["uncertainty"],
            0.0,  # pace_z (default)
            0.0,  # jk_synergy
            0.0,  # tr_synergy
            0.0,  # rest_idx
        ]
        X_data.append(feat)
        metadata.append({"hr_no": hr_no, "hr_name": item.hrName, "odds": item.winOdds})

    if not X_data:
        raise ValueError("No valid race data after preprocessing")

    return X_data, metadata


def _assemble_results(
    probs: List[float], metadata: List[Dict[str, Any]], kelly: KellyOptimizer
) -> List[Dict[str, Any]]:
    """예측 결과 조립"""
    results = []
    for i, prob in enumerate(probs):
        m = metadata[i]
        analysis = kelly.analyze_bet_value(prob, float(m["odds"] or 0.0))
        results.append(
            {
                "hr_no": m["hr_no"],
                "hr_name": m["hr_name"],
                "win_prob": round(prob, 4),
                "market_odds": m["odds"],
                **analysis,
            }
        )
    return results


@app.on_event("startup")
def load_model() -> None:
    """시작 시 모델 로딩 (레거시 지원)"""
    global model
    model = get_model()


@app.get("/")
def health_check(model: Any = Depends(get_model)) -> Dict[str, Any]:
    return {"status": "online", "model_loaded": model is not None}


@app.post("/predict/v2")
async def predict_race(
    request: PredictionRequest,
    db: KRA_DB_Helper = Depends(get_db),
    kelly: KellyOptimizer = Depends(get_kelly_optimizer),
    model: Any = Depends(get_model),
) -> Dict[str, Any]:
    """
    [v22.10] 경주 예측 엔드포인트.
    API로부터 받은 정제된 경주 정보를 입력받아 확률 및 가치 분석을 반환합니다.
    """
    if model is None:
        raise HTTPException(status_code=503, detail="Prediction model not loaded")

    if not request.race_data:
        raise HTTPException(status_code=400, detail="No race data provided")

    try:
        # 1. 데이터 전처리
        X_data, metadata = _preprocess_race_data(request.race_data, db)

        # 2. 모델 예측
        scores = model.predict(X_data)
        probs = kelly.convert_rank_score_to_prob(list(scores))

        # 3. 결과 조립
        results = _assemble_results(probs, metadata, kelly)

        return {
            "race_no": request.race_data[0].rcNo if request.race_data else None,
            "predictions": sorted(results, key=lambda x: x["win_prob"], reverse=True),
        }

    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e)) from e
    except HTTPException:
        raise  # FastAPI 예외는 그대로 전달
    except Exception as e:
        logger.error(f"Unexpected prediction error: {e}")
        raise HTTPException(status_code=500, detail="Internal prediction error") from e
