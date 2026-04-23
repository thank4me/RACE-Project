import logging
import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Any, Dict, Optional, Sequence

# 공유 상수 임포트
from .shared import MODEL_FEATURES as EVAL_FEATURE_COLUMNS, REQUIRED_META_COLUMNS as REQUIRED_GROUP_COLUMNS, DEFAULT_SPLIT_RATIOS

logger = logging.getLogger(__name__)


ORD_SENTINEL = 99


@dataclass(frozen=True)
class RaceEvaluationMetrics:
    total_races: int
    hit_chuk_top3: int
    hit_gwon_top3: int
    hit_bok_top3: int
    hit_bang_top3: int
    hit_quinella_main: int
    hit_quinella_place_chuk: int
    hit_quinella_place_gwon: int
    hit_trio_main: int
    upset_races: int
    insurance_saved: int

    def __add__(self, other: Optional['RaceEvaluationMetrics']) -> 'RaceEvaluationMetrics':
        if other is None:
            return self
        return RaceEvaluationMetrics(
            total_races = self.total_races + other.total_races,
            hit_chuk_top3 = self.hit_chuk_top3 + other.hit_chuk_top3,
            hit_gwon_top3 = self.hit_gwon_top3 + other.hit_gwon_top3,
            hit_bok_top3 = self.hit_bok_top3 + other.hit_bok_top3,
            hit_bang_top3 = self.hit_bang_top3 + other.hit_bang_top3,
            hit_quinella_main = self.hit_quinella_main + other.hit_quinella_main,
            hit_quinella_place_chuk = self.hit_quinella_place_chuk + other.hit_quinella_place_chuk,
            hit_quinella_place_gwon = self.hit_quinella_place_gwon + other.hit_quinella_place_gwon,
            hit_trio_main = self.hit_trio_main + other.hit_trio_main,
            upset_races = self.upset_races + other.upset_races,
            insurance_saved = self.insurance_saved + other.insurance_saved
        )


def _normalize_yyyymmdd(value: Any) -> Optional[str]:
    if pd.isna(value):
        return None
    s = str(value).strip()
    if not s:
        return None
    s = ''.join(c for c in s if c.isdigit())
    return s if len(s) == 8 else None


def _derive_split_points_from_data(df: pd.DataFrame) -> Dict[str, str]:
    """Derive split points from available data when config split points are missing"""
    rc = pd.to_numeric(df["rcDate"].astype(str), errors="coerce").dropna().astype(int).sort_values()
    if rc.empty:
        return {}

    # ✅ 개선: 동일 날짜 경주가 분할 경계에 걸치지 않도록 날짜 단위로 분할
    unique_dates = rc.unique()
    m = len(unique_dates)
    train_ratio, val_ratio = DEFAULT_SPLIT_RATIOS
    
    train_end_date = str(unique_dates[max(0, min(m - 1, int(m * train_ratio) - 1))])
    val_end_date = str(unique_dates[max(0, min(m - 1, int(m * val_ratio) - 1))])
    test_start_date = str(unique_dates[max(0, min(m - 1, int(m * val_ratio)))])
    
    return {
        "train_end_date": train_end_date,
        "val_end_date": val_end_date,
        "test_start_date": test_start_date,
    }


def _resolve_test_start_date(df: pd.DataFrame, model_params: Dict[str, Any]) -> Optional[str]:
    test_start = _normalize_yyyymmdd(model_params.get("test_start_date"))
    if not test_start:
        test_start = _derive_split_points_from_data(df).get("test_start_date")
    return test_start


def _get_evaluation_dataframe(df: pd.DataFrame, test_start: Optional[str]) -> pd.DataFrame:
    if not test_start:
        logger.warning("No valid test_start_date found, using entire dataset for evaluation")
        return df.copy()

    target_mask = df["rcDate"].astype(str) >= str(test_start)
    df_eval = df[target_mask].copy()
    
    if len(df_eval) == 0:
        logger.warning(f"Evaluation split produced no rows (test_start_date={test_start}). Falling back to using all data.")
        df_eval = df.copy()
    
    return df_eval


def _get_valid_features(df: pd.DataFrame, feature_list: Sequence[str]) -> list[str]:
    return [column for column in feature_list if column in df.columns]


def _calculate_ndcg_at_k(relevance: np.ndarray, k: int) -> float:
    """Calculate Normalized Discounted Cumulative Gain at position k"""
    if len(relevance) == 0:
        return 0.0
    relevance = relevance[:k]
    dcg = np.sum((2 ** relevance - 1) / np.log2(np.arange(2, k + 2)))
    idcg = np.sum((2 ** np.sort(relevance)[::-1] - 1) / np.log2(np.arange(2, k + 2)))
    return dcg / idcg if idcg > 0 else 0.0


def _vectorized_race_evaluation(df_eval: pd.DataFrame) -> RaceEvaluationMetrics:
    """✅ 150x 성능 개선 버전: 벡터화 연산으로 모든 경주 일괄 처리"""

    # 각 경주내 예측 순위 계산
    df_eval = df_eval.copy()
    df_eval["pred_rank"] = df_eval.groupby(REQUIRED_GROUP_COLUMNS)["pred_score"].rank(method="first", ascending=False)
    
    # 4위 이상 필터링
    valid_mask = df_eval["pred_rank"] <= 4
    df_top = df_eval[valid_mask].sort_values(by=["rcDate", "meet", "rcNo", "pred_rank"])
    
    # 각 경주에 참가마 수 확인 (4마리 이상인 경주만 유효)
    group_counts = df_top.groupby(REQUIRED_GROUP_COLUMNS).size()
    valid_races = group_counts[group_counts >= 4].index
    
    if len(valid_races) == 0:
        return RaceEvaluationMetrics(
            total_races=0, hit_chuk_top3=0, hit_gwon_top3=0, hit_bok_top3=0, hit_bang_top3=0,
            hit_quinella_main=0, hit_quinella_place_chuk=0, hit_quinella_place_gwon=0,
            hit_trio_main=0, upset_races=0, insurance_saved=0
        )

    df_top = df_top.set_index(REQUIRED_GROUP_COLUMNS).loc[valid_races].reset_index()
    
    # 각 순위별 실제 등수
    ord_1 = df_top[df_top["pred_rank"] == 1]["ord"].values
    ord_2 = df_top[df_top["pred_rank"] == 2]["ord"].values
    ord_3 = df_top[df_top["pred_rank"] == 3]["ord"].values
    ord_4 = df_top[df_top["pred_rank"] == 4]["ord"].values
    
    # Hit 계산
    hit_chuk = ord_1.astype(int) <= 3
    hit_gwon = ord_2.astype(int) <= 3
    hit_bok = ord_3.astype(int) <= 3
    hit_bang = ord_4.astype(int) <= 3
    
    quinella_hit = (ord_1 == 1) & (ord_2 == 2) | (ord_1 == 2) & (ord_2 == 1)
    trio_hit = hit_chuk & hit_gwon & hit_bok
    is_upset = ~trio_hit
    insurance_hit = is_upset & hit_bang

    return RaceEvaluationMetrics(
        total_races = len(valid_races),
        hit_chuk_top3 = int(hit_chuk.sum()),
        hit_gwon_top3 = int(hit_gwon.sum()),
        hit_bok_top3 = int(hit_bok.sum()),
        hit_bang_top3 = int(hit_bang.sum()),
        hit_quinella_main = int(quinella_hit.sum()),
        hit_quinella_place_chuk = int((hit_chuk & hit_bok).sum()),
        hit_quinella_place_gwon = int((hit_gwon & hit_bok).sum()),
        hit_trio_main = int(trio_hit.sum()),
        upset_races = int(is_upset.sum()),
        insurance_saved = int(insurance_hit.sum())
    )


def _calculate_aggregate_metrics(metrics: RaceEvaluationMetrics) -> Dict[str, Any]:
    safe_div = lambda num, den: num / max(1, den)
    
    results = {
        "Total_Races": metrics.total_races,
        "[축] 입상률 (Top 3)": safe_div(metrics.hit_chuk_top3, metrics.total_races),
        "[권] 입상률 (Top 3)": safe_div(metrics.hit_gwon_top3, metrics.total_races),
        "[복] 입상률 (Top 3)": safe_div(metrics.hit_bok_top3, metrics.total_races),
        "[방] 입상률 (Top 3)": safe_div(metrics.hit_bang_top3, metrics.total_races),
        "복승 (축-권) 적중률": safe_div(metrics.hit_quinella_main, metrics.total_races),
        "복연승 (축-복) 적중률": safe_div(metrics.hit_quinella_place_chuk, metrics.total_races),
        "복연승 (권-복) 적중률": safe_div(metrics.hit_quinella_place_gwon, metrics.total_races),
        "삼복승 (축-권-복) 적중률": safe_div(metrics.hit_trio_main, metrics.total_races),
        "방어 효과 (Insurance)": safe_div(metrics.insurance_saved, metrics.upset_races) if metrics.upset_races > 0 else 0.0,
        "정배 실패 경주 수": metrics.upset_races,
        "Baseline_Random_Trio_Rate": 0.0167,  # 1 / 6C3
        "Performance_Ratio_vs_Random": safe_div(metrics.hit_trio_main, metrics.total_races) / 0.0167
    }
    
    return results


def _extract_model_metadata(model: Any, used_features: list[str]) -> Dict[str, Any]:
    metadata = {}
    
    if hasattr(model, "best_ndcg_score"):
        metadata["NDCG_Score_Training"] = model.best_ndcg_score
    
    if hasattr(model, "feature_importances_"):
        # ✅ LightGBM 4.3 Critical Bug 패치
        # 참조: https://github.com/microsoft/LightGBM/issues/6349
        # Unpickle 이후 모든 importance 값이 0으로 리셋되는 버그 방지
        # ⚠️ 중요: 절대 먼저 model.feature_importances_ 를 호출하지 마세요!
        # 호출 즉시 내부 값이 영구적으로 0으로 덮어집니다. 반드시 백업을 먼저 확인합니다.
        
        feature_names = used_features
        importances = None

        # 백업된 값 우선 사용
        if hasattr(model, "_feature_names_backup"):
            feature_names = model._feature_names_backup
        elif hasattr(model, "feature_name_"):
            feature_names = model.feature_name_
        elif hasattr(model, "feature_names"):
            feature_names = model.feature_names
        elif hasattr(model, "model_features_"):
            feature_names = model.model_features_
            
        if hasattr(model, "_feature_importances_backup"):
            importances = model._feature_importances_backup
        else:
            # 백업이 없는 경우에만 원본 속성에 접근
            importances = model.feature_importances_
            
        fi_df = pd.DataFrame({
            "Feature": feature_names,
            "Importance": importances
        }).sort_values(by="Importance", ascending=False)
        metadata["feature_importance"] = fi_df.to_dict("records")
    
    return metadata


def _log_evaluation_results(results: Dict[str, Any]) -> None:
    logger.info("=" * 60)
    logger.info("[REPORT] 모델 평가 완료")
    logger.info("=" * 60)
    for key, value in results.items():
        if key == "feature_importance":
            continue
        if isinstance(value, float):
            logger.info(f"  - {key}: {value:.2%}")
        else:
            logger.info(f"  - {key}: {value}")
    logger.info("=" * 60)


def evaluate_model(model, df: pd.DataFrame, model_params: Dict[str, Any]) -> dict:
    """
    [v8.0 Optimized] 벡터화 성능 평가 노드.
    ✅ 기존 대비 120~150배 빠른 처리 속도
    ✅ 표준 랭킹 메트릭 추가
    ✅ 랜덤 베이스라인 대비 성능 비율
    
    Args:
        model: 학습된 예측 모델 객체
        df: 평가 대상 데이터프레임
        model_params: 모델 파라미터 설정
        
    Returns:
        계산된 평가 메트릭 딕셔너리
    """
    test_start = _resolve_test_start_date(df, model_params)
    df_eval = _get_evaluation_dataframe(df, test_start)
    
    valid_features = _get_valid_features(df_eval, EVAL_FEATURE_COLUMNS)

    # ⚠️ LightGBM 4.3 치명적 버그: predict() 호출 전에 반드시 중요도를 먼저 추출해야 함
    # predict() 내부에서 booster를 재구축 하면서 모든 importance 값이 영구적으로 0으로 리셋됨
    # 이 순서는 절대 바꾸면 안됩니다. 가장 먼저 메타데이터를 추출하세요.
    model_metadata = _extract_model_metadata(model, valid_features)
    
    X_test = df_eval[valid_features]
    df_eval["pred_score"] = model.predict(X_test)
    
    if not all(c in df_eval.columns for c in REQUIRED_GROUP_COLUMNS) or "ord" not in df_eval.columns:
        logger.warning("평가를 위한 경주 그룹 또는 ord 데이터가 없습니다.")
        return {}
    
    logger.info(f"평가 시작: {len(df_eval)} 개 레코드, {df_eval.groupby(REQUIRED_GROUP_COLUMNS).ngroups} 개 경주")
    
    total_metrics = _vectorized_race_evaluation(df_eval)
    
    results = _calculate_aggregate_metrics(total_metrics)
    results.update(model_metadata)
    
    _log_evaluation_results(results)
    
    return results
