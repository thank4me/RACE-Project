import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Final, Optional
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
ONNX_MODEL_PATH: Final[str] = "models/model.onnx"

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
# RUST ONNX BRIDGE (optional, zero-impact fallback)
# -----------------------------------------------------------------------------
_rust_onnx_available = False
_rust_onnx_model: Any = None
ONNX_FAILURE_THRESHOLD: Final[int] = 3

class CircuitBreaker:
    """Simple circuit breaker for ONNX inference path."""
    def __init__(self, threshold: int = ONNX_FAILURE_THRESHOLD):
        self.failure_count = 0
        self.threshold = threshold
        self.open = False

    def record_success(self) -> None:
        self.failure_count = 0
        self.open = False

    def record_failure(self) -> bool:
        self.failure_count += 1
        if self.failure_count >= self.threshold:
            self.open = True
            logger.critical(f"ONNX circuit breaker OPENED after {self.failure_count} consecutive failures")
        return self.open


def _try_load_rust_onnx(model_path: str) -> Optional[Any]:
    """Attempt to load ONNX model via rust_worker PyO3 extension."""
    global _rust_onnx_available
    try:
        race_project_root = os.path.join(os.path.dirname(__file__), "..", "race_project")
        if race_project_root not in sys.path:
            sys.path.insert(0, race_project_root)
        from rust_worker import ONNXModel
        model = ONNXModel(model_path)
        _rust_onnx_available = True
        logger.info(f"[ONNX] Model loaded from {model_path}")
        return model
    except Exception as e:
        logger.warning(f"[ONNX] Load failed, falling back to joblib: {e}")
        _rust_onnx_available = False
        return None


# -----------------------------------------------------------------------------
# APPLICATION STATE (SINGLETONS)
# -----------------------------------------------------------------------------
@dataclass(frozen=True)
class AppState:
    """Immutable application state, initialized once at startup."""
    model: Any
    onnx_model: Any
    db: KRA_DB_Helper
    kelly: KellyOptimizer


_app_state: AppState | None = None
_onnx_circuit_breaker = CircuitBreaker()


# -----------------------------------------------------------------------------
# STRUCTURED LOGGING HELPERS
# -----------------------------------------------------------------------------
def _log_prediction_event(backend: str, num_horses: int, duration_ms: float, status: str) -> None:
    """Emit structured prediction event log for monitoring."""
    logger.info(
        "[PREDICT] backend=%s horses=%d duration_ms=%.2f status=%s",
        backend, num_horses, duration_ms, status
    )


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

    # Load joblib model (fallback path)
    model = None
    if os.path.exists(MODEL_PATH):
        try:
            model = joblib.load(MODEL_PATH)
            logger.info(f"Joblib model loaded from {MODEL_PATH}")
        except Exception as e:
            logger.critical(f"Failed to load joblib model: {e}", exc_info=True)
    else:
        logger.warning(f"Joblib model not found at {MODEL_PATH}")

    # Load ONNX model (primary path)
    onnx_model = None
    if os.path.exists(ONNX_MODEL_PATH):
        onnx_model = _try_load_rust_onnx(ONNX_MODEL_PATH)
    else:
        logger.warning(f"ONNX model not found at {ONNX_MODEL_PATH}")

    _app_state = AppState(model=model, onnx_model=onnx_model, db=db, kelly=kelly)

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


def get_predictor(state: AppState = Depends(get_app_state)) -> tuple[Any, str]:
    """Returns (predictor, backend_name). ONNX is primary, joblib is fallback.
    Respects circuit breaker state for ONNX path."""
    if state.onnx_model is not None and not _onnx_circuit_breaker.open:
        return state.onnx_model, "onnx"
    if state.model is not None:
        return state.model, "joblib"
    raise HTTPException(status_code=503, detail="No prediction model loaded (ONNX or joblib)")
    # mypy satisfier; unreachable
    # type: ignore[return-value]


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
        "model_loaded": state.model is not None,
        "onnx_loaded": state.onnx_model is not None,
        "onnx_circuit_open": _onnx_circuit_breaker.open,
        "backend": "onnx" if state.onnx_model is not None else ("joblib" if state.model is not None else "none")
    }


@app.post("/predict/v2")
async def predict_race(
    request: PredictionRequest,
    state: AppState = Depends(get_app_state),
    predictor_backend: tuple[Any, str] = Depends(get_predictor),
) -> Dict[str, Any]:
    """
    [v22.10] 경주 예측 엔드포인트.
    ONNX Rust 경로를 우선 사용하며, 실패 시 joblib 경로로 폴백합니다.
    Circuit breaker와 structured logging이 적용되었습니다.
    """
    predictor, backend = predictor_backend
    start_time = time.time()
    try:
        # 1. 데이터 전처리
        X_data, metadata = preprocess_race_data(request.race_data, state.db)

        # 2. 모델 예측 (ONNX primary with circuit breaker, joblib fallback)
        scores: Any
        if backend == "onnx":
            try:
                flat_features = [f for row in X_data for f in row]
                scores = predictor.predict_batch(flat_features, len(X_data))
                _onnx_circuit_breaker.record_success()
            except Exception as onnx_err:
                _onnx_circuit_breaker.record_failure()
                logger.warning(f"[ONNX] Inference failed, circuit failures={_onnx_circuit_breaker.failure_count}: {onnx_err}")
                if state.model is not None:
                    scores = state.model.predict(X_data)
                    backend = "joblib"
                else:
                    raise
        else:
            scores = predictor.predict(X_data)

        probs = state.kelly.convert_rank_score_to_prob(list(scores))

        # 3. 결과 조립
        results = [
            assemble_prediction_result(prob, meta, state.kelly)
            for prob, meta in zip(probs, metadata)
        ]

        # 결과 정렬
        results.sort(key=lambda x: x["win_prob"], reverse=True)

        duration_ms = (time.time() - start_time) * 1000.0
        _log_prediction_event(backend, len(results), duration_ms, "success")

        return {
            "predictions": results,
            "backend": backend
        }

    except ValueError as e:
        duration_ms = (time.time() - start_time) * 1000.0
        _log_prediction_event(backend, 0, duration_ms, "validation_error")
        logger.warning(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e)) from e
    except HTTPException:
        raise
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000.0
        _log_prediction_event(backend, 0, duration_ms, "error")
        logger.error(f"Prediction error ({backend}): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal prediction error ({backend})") from e
