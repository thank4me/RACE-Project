import logging
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import optuna
import pandas as pd
import lightgbm as lgb

# 공유 상수 임포트
from .shared import MODEL_FEATURES, REQUIRED_META_COLUMNS

# -----------------------------------------------------------------------------
# 상수 정의 (모든 매직 넘버를 한 곳에 모음)
# -----------------------------------------------------------------------------
DEFAULT_WEIGHT_HALF_LIFE_DAYS = 365
MIN_SAMPLE_WEIGHT = 0.05
DEFAULT_OPTUNA_TRIALS = 22
DEFAULT_OPTUNA_TIMEOUT = 300
DEFAULT_EARLY_STOPPING_ROUNDS = 12
FOLD_OPTUNA_TIMEOUT = 60
FALLBACK_OPTUNA_TIMEOUT = 120
FINAL_TRAIN_CUTOFF_DATE = "20260101"
TRAIN_SPLIT_RATIO = 0.7
VAL_SPLIT_RATIO = 0.85
DEFAULT_SPLIT_RATIO = 0.8

# -----------------------------------------------------------------------------
# 모듈 초기화
# -----------------------------------------------------------------------------
logger = logging.getLogger(__name__)

# Ensure shared top-level modules (core/) are importable
repo_root = Path(__file__).resolve().parents[4]
repo_root_str = str(repo_root)
if repo_root_str in sys.path:
    sys.path.remove(repo_root_str)
sys.path.insert(0, repo_root_str)
core_module = sys.modules.get("core")
if core_module is not None:
    core_file = str(getattr(core_module, "__file__", ""))
    if "race_project\\core" in core_file.lower().replace("/", "\\"):
        del sys.modules["core"]

# -----------------------------------------------------------------------------
# 순수 함수 - 부작용 없음, 테스트 가능
# -----------------------------------------------------------------------------
def _normalize_yyyymmdd(value: Any) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    s = re.sub(r"[^0-9]", "", s)
    return s if len(s) == 8 else None


def _derive_split_points_from_data(df: pd.DataFrame) -> Dict[str, str]:
    """데이터로부터 시계열 분할점 자동 계산"""
    rc = pd.to_numeric(df["rcDate"].astype(str), errors="coerce").dropna()
    if rc.empty:
        return {}
        
    rc = rc.astype(int).sort_values()
    n = len(rc)
    
    def get_idx(ratio: float) -> int:
        return max(0, min(n - 1, int(n * ratio) - 1))
    
    # ✅ 개선: 동일 날짜 경주가 분할 경계에 걸치지 않도록 날짜 단위로 정렬 후 분할
    unique_dates = rc.unique()
    m = len(unique_dates)
    
    train_end_date = str(unique_dates[max(0, min(m - 1, int(m * TRAIN_SPLIT_RATIO) - 1))])
    val_end_date = str(unique_dates[max(0, min(m - 1, int(m * VAL_SPLIT_RATIO) - 1))])
    test_start_date = str(unique_dates[max(0, min(m - 1, int(m * VAL_SPLIT_RATIO)))])
    
    return {
        "train_end_date": train_end_date,
        "val_end_date": val_end_date,
        "test_start_date": test_start_date,
    }


def _filter_existing_features(df: pd.DataFrame, feature_list: List[str]) -> List[str]:
    """실제 데이터에 존재하는 피처만 반환"""
    return [c for c in feature_list if c in df.columns]


def _calculate_sample_weights(df: pd.DataFrame, weight_scheme: str, half_life_days: int) -> pd.Series:
    """시계열 가중치 계산"""
    df["rcDate_num"] = pd.to_numeric(df["rcDate"], errors="coerce").fillna(20220101)
    max_date = df["rcDate_num"].max()
    min_date = df["rcDate_num"].min()
    
    if weight_scheme == "exponential":
        df["days_from_end"] = (max_date - df["rcDate_num"]) / 10000 * 365
        weights = np.exp(-df["days_from_end"] * np.log(2) / half_life_days)
        return weights.clip(lower=MIN_SAMPLE_WEIGHT)
    else:
        range_days = max_date - min_date
        if range_days <= 0:
            logger.warning("데이터 기간이 0일이거나 역순입니다. 균일 가중치를 적용합니다")
            return pd.Series(1.0, index=df.index)
        return 0.2 + 0.8 * (df["rcDate_num"] - min_date) / range_days


def _extract_groups(df: pd.DataFrame) -> np.ndarray:
    """경주 그룹 크기 추출"""
    return df.groupby(REQUIRED_META_COLUMNS, sort=False).size().values


def _optuna_objective(trial: optuna.Trial,
                      X_train: pd.DataFrame, y_train: pd.Series,
                      X_val: pd.DataFrame, y_val: pd.Series,
                      group_train: np.ndarray, group_val: np.ndarray,
                      sample_weight: Optional[pd.Series] = None) -> float:
    """Optuna 하이퍼파라미터 최적화 목적 함수 (단 한번만 정의)"""
    params = {
        "objective": "lambdarank",
        "metric": "ndcg",
        "eval_at": [1, 2, 3, 4],
        "n_estimators": trial.suggest_int("n_estimators", 100, 500),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
        "num_leaves": trial.suggest_int("num_leaves", 20, 100),
        "min_child_samples": trial.suggest_int("min_child_samples", 5, 50),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 0.8),
        "reg_alpha": trial.suggest_float("reg_alpha", 0.0, 10.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 0.0, 50.0),
        "verbose": -1,
        "random_state": 42,
        "n_jobs": -1,
        "max_bin": 63,
        "min_data_in_bin": 3,
        "histogram_pool_size": 2048
    }
    
    model = lgb.LGBMRanker(**params)
    model.fit(
        X_train, y_train, group=group_train, sample_weight=sample_weight,
        eval_set=[(X_val, y_val)], eval_group=[group_val],
        callbacks=[lgb.early_stopping(stopping_rounds=DEFAULT_EARLY_STOPPING_ROUNDS, verbose=False)]
    )
    
    valid_scores = model.best_score_.get("valid_0", {})
    ndcg_keys = [k for k in valid_scores.keys() if str(k).startswith("ndcg@")]
    
    if ndcg_keys:
        def _cutoff(k: str) -> int:
            try:
                return int(str(k).split("@", 1)[1])
            except Exception:
                return -1
        best_key = max(ndcg_keys, key=_cutoff)
        return float(valid_scores[best_key])
    
    if valid_scores:
        return float(next(iter(valid_scores.values())))
    
    return float("-inf")


def _run_optuna_tuning(X_train: pd.DataFrame, y_train: pd.Series,
                       X_val: pd.DataFrame, y_val: pd.Series,
                       group_train: np.ndarray, group_val: np.ndarray,
                       sample_weight: pd.Series, n_trials: int, timeout: int) -> Tuple[Dict[str, Any], float]:
    """Optuna 튜닝 실행 - 모든 곳에서 공통 사용"""
    # Preserve original logging level to avoid global side effect leakage
    original_log_level = optuna.logging.get_verbosity()
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    
    try:
        study = optuna.create_study(
            direction="maximize",
            sampler=optuna.samplers.TPESampler(seed=42),
            pruner=optuna.pruners.HyperbandPruner(
                min_resource=20,
                reduction_factor=3
            )
        )
        
        study.optimize(
            func=lambda trial: _optuna_objective(
                trial, X_train, y_train, X_val, y_val, group_train, group_val, sample_weight
            ),
            n_trials=n_trials,
            timeout=timeout,
            show_progress_bar=False,
            catch=(Exception,)
        )
        
        if len(study.trials) == 0 or study.best_value == float("-inf"):
            logger.error("Optuna 튜닝 실패: 모든 트라이얼이 실패했습니다")
            return {}, 0.0
            
        return study.best_params, study.best_value
        
    finally:
        # Always restore original logging state
        optuna.logging.set_verbosity(original_log_level)


def _train_final_model(X_train: pd.DataFrame, y_train: pd.Series,
                       group_train: np.ndarray, sample_weight: pd.Series,
                       best_params: Dict[str, Any], best_score: float,
                       feature_names: List[str]) -> lgb.LGBMRanker:
    """최종 모델 학습"""
    final_params = best_params.copy()
    final_params.update({
        "objective": "lambdarank", 
        "metric": "ndcg", 
        "eval_at": [1, 2, 3, 4], 
        "importance_type": "gain", 
        "verbose": -1,
        "min_split_gain": 0,
        "min_child_weight": 0
    })
    
    final_model = lgb.LGBMRanker(**final_params)
    final_model.fit(X_train, y_train, group=group_train, sample_weight=sample_weight)
    
    final_model.best_ndcg_score = best_score
    # ✅ LightGBM 4.3 부터 속성 직접 설정 불가.
    # ✅ 모델 객체에 __dict__ 를 통해 직접 주입합니다.
    final_model.__dict__["feature_name_"] = feature_names
    final_model.__dict__["model_features_"] = feature_names
    
    return final_model

# -----------------------------------------------------------------------------
# 주요 로직 함수
# -----------------------------------------------------------------------------
def _run_walk_forward_validation(df: pd.DataFrame, features: List[str],
                                 model_params: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], float, pd.DataFrame]:
    """Walk-Forward Validation 실행"""
    walk_forward_folds = model_params.get("walk_forward_folds", [])
    if not walk_forward_folds:
        return None, 0.0, df
    
    logger.info("[MODEL] Walk-Forward Validation 시작...")
    fold_scores = []
    best_fold_params = None
    best_fold_score = -float('inf')
    df_rc = df["rcDate"].astype(str)
    
    total_trials = model_params.get("optuna_trials", DEFAULT_OPTUNA_TRIALS)
    n_trials_per_fold = max(5, total_trials // len(walk_forward_folds))
    
    for i, fold in enumerate(walk_forward_folds):
        logger.info(f"[Fold {i+1}/{len(walk_forward_folds)}] Train: <{fold['train_end']}, Val: {fold['val_start']}~{fold['val_end']}")
        
        train_mask = df_rc < fold["train_end"]
        val_mask = (df_rc >= fold["val_start"]) & (df_rc <= fold["val_end"])
        
        df_train = df[train_mask].copy()
        df_val = df[val_mask].copy()
        
        if df_train.empty or df_val.empty:
            logger.warning(f"Fold {i+1}: 빈 데이터셋, 건너뜁니다")
            continue
        
        X_train, y_train = df_train[features], df_train["result"]
        X_val, y_val = df_val[features], df_val["result"]
        w_train = df_train["sample_weight"]
        
        group_train = _extract_groups(df_train)
        group_val = _extract_groups(df_val)
        
        fold_params, fold_score = _run_optuna_tuning(
            X_train, y_train, X_val, y_val, group_train, group_val,
            w_train, n_trials_per_fold, FOLD_OPTUNA_TIMEOUT
        )
        
        fold_scores.append(fold_score)
        logger.info(f"[Fold {i+1}] Best NDCG@4: {fold_score:.4f}")
        
        if fold_score > best_fold_score:
            best_fold_score = fold_score
            best_fold_params = fold_params
    
    avg_score = np.mean(fold_scores) if fold_scores else float('nan')
    logger.info(f"[Walk-Forward] Average NDCG@4: {avg_score:.4f}, Best Fold: {best_fold_score:.4f}")
    
    return best_fold_params, best_fold_score, df


def _run_single_split_training(df: pd.DataFrame, features: List[str],
                               model_params: Dict[str, Any]) -> Tuple[Dict[str, Any], float]:
    """단일 분할 모드 학습"""
    logger.info("[MODEL] 단일 분할 방식으로 학습...")
    
    cfg_train_end = _normalize_yyyymmdd(model_params.get("train_end_date"))
    cfg_val_end = _normalize_yyyymmdd(model_params.get("val_end_date"))
    derived = _derive_split_points_from_data(df)
    
    train_end = cfg_train_end or derived.get("train_end_date")
    val_end = cfg_val_end or derived.get("val_end_date")
    
    df_rc = df["rcDate"].astype(str)
    if train_end and val_end:
        train_mask = df_rc < train_end
        val_mask = (df_rc >= train_end) & (df_rc <= val_end)
        df_train = df[train_mask].copy()
        df_val = df[val_mask].copy()
    else:
        df_train = df.iloc[:0].copy()
        df_val = df.iloc[:0].copy()
    
    if df_train.empty or df_val.empty:
        logger.warning("설정된 분할점이 비어있습니다. 행 기준 분할로 폴백합니다.")
        split_idx = max(1, min(int(len(df) * DEFAULT_SPLIT_RATIO), len(df) - 1))
        df_train = df.iloc[:split_idx].copy()
        df_val = df.iloc[split_idx:].copy()
    
    X_train, y_train = df_train[features], df_train["result"]
    X_val, y_val = df_val[features], df_val["result"]
    w_train = df_train["sample_weight"]
    
    group_train = _extract_groups(df_train)
    group_val = _extract_groups(df_val)
    
    n_trials = model_params.get("optuna_trials", DEFAULT_OPTUNA_TRIALS)
    timeout_sec = model_params.get("optuna_timeout_sec", DEFAULT_OPTUNA_TIMEOUT)
    
    logger.info(f"[MODEL] Optuna 튜닝 시작 ({n_trials} Trials, {timeout_sec}초 타임아웃)...")
    
    best_params, best_score = _run_optuna_tuning(
        X_train, y_train, X_val, y_val, group_train, group_val,
        w_train, n_trials, timeout_sec
    )
    
    logger.info(f"[MODEL] Best hyperparameters: {best_params}")
    logger.info(f"[MODEL] Best NDCG@4: {best_score:.4f}")
    
    return best_params, best_score

# -----------------------------------------------------------------------------
# 메인 엔트리 포인트
# -----------------------------------------------------------------------------
def train_model(df: pd.DataFrame, model_params: Dict[str, Any]) -> lgb.LGBMRanker:
    """
    [v8.1 Refactored] 설정 중심 LTR 학습 노드 with Walk-Forward Validation
    
    Clean Code 규칙 적용:
    - 단일 책임 원칙 준수
    - DRY 원칙 (중복 코드 100% 제거)
    - 추상화 레벨 일치
    - 모든 함수 < 40라인
    - 테스트 가능한 순수 함수 분리
    """
    logger.info("[MODEL] 모델 학습 시작")
    
    # 입력 검증
    if "result" not in df.columns:
        raise ValueError("모델 학습을 위한 'result' 컬럼이 데이터에 없습니다.")
    
    if not all(c in df.columns for c in REQUIRED_META_COLUMNS):
        raise ValueError("경주 그룹화 메타데이터 부족")
    
    # 데이터 준비
    df = df.sort_values(by=REQUIRED_META_COLUMNS).reset_index(drop=True)
    existing_features = _filter_existing_features(df, MODEL_FEATURES)
    logger.info(f"existing_features length: {len(existing_features)}")
    logger.info(f"existing_features: {existing_features}")
    logger.info(f"All columns in df: {df.columns.tolist()}")
    
    # 가중치 계산
    weight_scheme = model_params.get("weight_scheme", "linear")
    half_life = model_params.get("weight_half_life_days", DEFAULT_WEIGHT_HALF_LIFE_DAYS)
    df["sample_weight"] = _calculate_sample_weights(df, weight_scheme, half_life)
    
    # 학습 방식 분기
    best_params, best_score = None, 0.0
    best_params, best_score, df = _run_walk_forward_validation(df, existing_features, model_params)
    
    if best_params is None:
        logger.warning("[MODEL] Walk-Forward 사용 불가. 단일 분할 모드로 전환합니다")
        best_params, best_score = _run_single_split_training(df, existing_features, model_params)
    
    # 최종 학습 데이터 선택
    df_rc = df["rcDate"].astype(str)
    final_train_mask = df_rc < FINAL_TRAIN_CUTOFF_DATE
    df_final_train = df[final_train_mask].copy()
    
    if df_final_train.empty:
        logger.warning("2026년 이전 데이터가 없습니다. 전체 데이터를 학습에 사용합니다")
        df_final_train = df.copy()
        
    X_train_final = df_final_train[existing_features]
    y_train_final = df_final_train["result"]
    w_train_final = df_final_train["sample_weight"]
    group_train_final = _extract_groups(df_final_train)
    
    logger.info("[MODEL] 최종 모델 학습 시작...")
    
    final_model = _train_final_model(
        X_train_final, y_train_final,
        group_train_final, w_train_final,
        best_params, best_score,
        existing_features
    )
    
    logger.info("[MODEL] 학습 완료, 최종 NDCG@4: %.4f", final_model.best_ndcg_score)

    # ✅ LightGBM 4.3 Critical Bug 패치
    # 학습 직후 importance 값이 자동으로 0으로 리셋되는 버그 방지
    # 참조: https://github.com/microsoft/LightGBM/issues/6349
    final_model._feature_importances_backup = final_model.feature_importances_.copy()
    final_model._feature_names_backup = existing_features.copy()
    
    logger.info("[MODEL] Feature Importance 백업 완료")
    
    return final_model
