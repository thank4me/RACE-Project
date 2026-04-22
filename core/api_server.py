import logging
import os
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Final
from dataclasses import dataclass

import joblib
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from core.db_helper import KRA_DB_Helper
from core.kelly_optimizer import KellyOptimizer


logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# CONSTANTS & CONFIGURATION
# -----------------------------------------------------------------------------
MODEL_PATH: Final[str] = "models/lgbm_ranker.pkl"

# Feature position constants (self-documenting, searchable, single source of truth)
FEATURE_WG_HR: Final[int] = 0
FEATURE_WG_BUDAM: Final[int] = 1
FEATURE_ELO_RATING: Final[int] = 2
FEATURE_LATENT_ABILITY: Final[int] = 3
FEATURE_UNCERTAINTY: Final[int] = 4
FEATURE_PACE_Z: Final[int] = 5
FEATURE_JK_SYNERGY: Final[int] = 6
FEATURE_TR_SYNERGY: Final[int] = 7
FEATURE_REST_IDX: Final[int] = 8
EXPECTED_FEATURE_COUNT: Final[int] = 9


# -----------------------------------------------------------------------------
# APPLICATION STATE (SINGLETONS)
# -----------------------------------------------------------------------------
@dataclass(frozen=True)
class AppState:
    """Immutable application state, initialized once at startup."""
    model: Any
    db: KRA_DB_Helper
    kelly: KellyOptimizer


_app_state: AppState | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Proper FastAPI v0.95+ lifespan manager.
    Initializes singletons exactly once at application startup.
    No global mutable state, no race conditions.
    """
    global _app_state

    logger.info("Starting API Server initialization")

    # Initialize all stateless dependencies ONCE
    db = KRA_DB_Helper()
    kelly = KellyOptimizer()

    # Load model once at startup
    if not os.path.exists(MODEL_PATH):
        logger.critical(f"Model file not found at {MODEL_PATH}")
        model = None
    else:
        try:
            model = joblib.load(MODEL_PATH)
            logger.info(f"Model loaded successfully from {MODEL_PATH}")
        except Exception as e:
            logger.critical(f"Failed to load model: {e}", exc_info=True)
            model = None

    _app_state = AppState(model=model, db=db, kelly=kelly)

    yield

    # Cleanup on shutdown
    logger.info("API Server shutting down")
    _app_state = None


app = FastAPI(
    title="KRA Quant Engine v7.8 API",
    version="0.7.8",
    lifespan=lifespan
)


# -----------------------------------------------------------------------------
# REQUEST / RESPONSE SCHEMAS
# -----------------------------------------------------------------------------
class RaceDataItem(BaseModel):
    hrNo: str = Field(min_length=1, description="Horse registration number")
    hrName: str = Field(min_length=1, description="Horse name")
    wgHr: float = Field(gt=0, lt=1000, default=450.0, description="Horse weight")
    wgBudam: float = Field(gt=0, lt=200, default=55.0, description="Handicap weight")
    winOdds: float = Field(gt=0, description="Winning odds, must be positive")


class PredictionRequest(BaseModel):
    race_data: List[RaceDataItem] = Field(min_length=1)


# -----------------------------------------------------------------------------
# DEPENDENCIES
# -----------------------------------------------------------------------------
def get_app_state() -> AppState:
    """Returns immutable singleton application state."""
    if _app_state is None:
        raise HTTPException(status_code=503, detail="Application not initialized")
    return _app_state


def get_model(state: AppState = Depends(get_app_state)) -> Any:
    if state.model is None:
        raise HTTPException(status_code=503, detail="Prediction model not loaded")
    return state.model


# -----------------------------------------------------------------------------
# PURE FUNCTIONS (no side effects, testable in isolation)
# -----------------------------------------------------------------------------
def build_feature_vector(item: RaceDataItem, horse_state: Dict[str, Any]) -> List[float]:
    """Build standardized feature vector from input data and horse state."""
    features = [0.0] * EXPECTED_FEATURE_COUNT
    features[FEATURE_WG_HR] = float(item.wgHr)
    features[FEATURE_WG_BUDAM] = float(item.wgBudam)
    features[FEATURE_ELO_RATING] = horse_state["elo_rating"]
    features[FEATURE_LATENT_ABILITY] = horse_state["latent_ability"]
    features[FEATURE_UNCERTAINTY] = horse_state["uncertainty"]
    return features


def assemble_prediction_result(prob: float, metadata: Dict[str, Any], kelly: KellyOptimizer) -> Dict[str, Any]:
    """Assemble single prediction result with kelly analysis."""
    odds = float(metadata["odds"]) if metadata["odds"] else 0.0
    analysis = kelly.analyze_bet_value(prob, odds)

    return {
        "hr_no": metadata["hr_no"],
        "hr_name": metadata["hr_name"],
        "win_prob": round(prob, 4),
        "market_odds": metadata["odds"],
        **analysis,
    }


# -----------------------------------------------------------------------------
# BUSINESS LOGIC
# -----------------------------------------------------------------------------
def preprocess_race_data(
    race_data: List[RaceDataItem],
    db: KRA_DB_Helper
) -> tuple[List[List[float]], List[Dict[str, Any]]]:
    """
    Validate and preprocess incoming race data.
    Each step is isolated and can be independently tested.
    """
    X_data: List[List[float]] = []
    metadata: List[Dict[str, Any]] = []

    for item in race_data:
        horse_state = db.get_horse_state(item.hrNo)
        if not horse_state:
            logger.warning(f"Horse state not found for hr_no: {item.hrNo}")
            continue

        features = build_feature_vector(item, horse_state)
        X_data.append(features)

        metadata.append({
            "hr_no": item.hrNo,
            "hr_name": item.hrName,
            "odds": item.winOdds
        })

    if not X_data:
        raise ValueError("No valid race data after preprocessing")

    return X_data, metadata


# -----------------------------------------------------------------------------
# ENDPOINTS
# -----------------------------------------------------------------------------
@app.get("/")
def health_check(state: AppState = Depends(get_app_state)) -> Dict[str, Any]:
    return {
        "status": "online",
        "model_loaded": state.model is not None
    }


@app.post("/predict/v2")
async def predict_race(
    request: PredictionRequest,
    state: AppState = Depends(get_app_state),
    model: Any = Depends(get_model),
) -> Dict[str, Any]:
    """
    [v22.10] 경주 예측 엔드포인트.
    API로부터 받은 정제된 경주 정보를 입력받아 확률 및 가치 분석을 반환합니다.
    """
    try:
        # 1. 데이터 전처리
        X_data, metadata = preprocess_race_data(request.race_data, state.db)

        # 2. 모델 예측
        scores = model.predict(X_data)
        probs = state.kelly.convert_rank_score_to_prob(list(scores))

        # 3. 결과 조립
        results = [
            assemble_prediction_result(prob, meta, state.kelly)
            for prob, meta in zip(probs, metadata)
        ]

        # 결과 정렬
        results.sort(key=lambda x: x["win_prob"], reverse=True)

        return {
            "predictions": results
        }

    except ValueError as e:
        logger.warning(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e)) from e
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Prediction error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal prediction error") from e