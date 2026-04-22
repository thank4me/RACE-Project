import logging
from typing import Any, Dict, List

import polars as pl

from core.schemas import KRARaceResult

# 로깅 설정
logger = logging.getLogger(__name__)


class KRADataProcessor:
    """[v22.10] Polars 기반 고성능 데이터 전처리 엔진.
    기존 Python 루프 기반의 클렌징을 벡터화 연산으로 대체하여 성능을 최적화합니다.
    """

    def __init__(self):
        """데이터 프로세서 초기화"""
        pass

    def process_race_results(
        self, results: List[Dict[str, Any]], is_entry_only: bool = False
    ) -> List[KRARaceResult]:
        """API 응답을 Polars로 정제한 후 Pydantic 모델 리스트로 변환합니다.

        Args:
            results: API 응답 데이터 리스트
            is_entry_only: 출전표만 처리하는 경우 True

        Returns:
            List[KRARaceResult]: 변환된 Pydantic 모델 리스트

        Raises:
            ValueError: 입력 데이터가 비어있는 경우
        """
        if not results:
            logger.warning("Empty results provided to process_race_results")
            return []

        try:
            df = self.clean_api_results(results, is_entry_only)
            if df.is_empty():
                logger.warning("DataFrame is empty after cleaning")
                return []

            processed_items, validation_errors = self._convert_to_models(df)

            if validation_errors > 0:
                logger.warning(
                    f"Completed processing with {validation_errors} validation errors"
                )

            return processed_items

        except Exception as e:
            logger.error(f"Failed to process race results: {e}")
            raise ValueError(f"Data processing failed: {e}") from e

    def _convert_to_models(self, df: pl.DataFrame) -> tuple[List[KRARaceResult], int]:
        """DataFrame 행을 Pydantic 모델로 변환하고 검증 오류를 카운트합니다.
        
        Args:
            df: 정제된 Polars DataFrame
            
        Returns:
            (성공적으로 변환된 모델 리스트, 검증 오류 건수)
        """
        processed_items: List[KRARaceResult] = []
        validation_errors = 0

        for row in df.to_dicts():
            try:
                processed_items.append(KRARaceResult.from_api_item(row))
            except Exception as e:
                validation_errors += 1
                horse_id = row.get('hrNo', 'unknown')
                logger.error(f"Schema Validation Error for row {horse_id}: {e}")

        return processed_items, validation_errors

    @staticmethod
    def clean_api_results(
        results: List[Dict[str, Any]], is_entry_only: bool = False
    ) -> pl.DataFrame:
        """KRA API 응답 리스트를 Polars DataFrame으로 변환하고 정규화합니다.

        Args:
            results: API 응답 데이터 리스트
            is_entry_only: 출전표만 처리하는 경우 True

        Returns:
            pl.DataFrame: 정제된 데이터프레임

        Raises:
            ValueError: 입력 데이터가 비어있는 경우
        """
        if not results:
            logger.warning("Empty results provided to clean_api_results")
            return pl.DataFrame()

        try:
            df = pl.DataFrame(results)

            # 1. 컬럼 매핑 보정
            rename_map = {
                "rc_date": "rcDate",
                "rc_no": "rcNo",
                "hr_no": "hrNo",
                "chul_no": "chulNo",
                "hr_name": "hrName",
                "jk_name": "jkName",
                "tr_name": "trName",
                "wg_budam": "wgBudam",
                "wg_hr": "wgHr",
                "rc_dist": "rcDist",
            }
            for k, v in rename_map.items():
                if k in df.columns and v not in df.columns:
                    df = df.rename({k: v})

            # 2. 정제할 컬럼군 정의
            float_cols = [
                "wgHr",
                "wgBudam",
                "winOdds",
                "plcOdds",
                "rcTime",
                "s1fTime",
                "g1fTime",
                "diffUnit",
                "weight",
            ]
            int_cols = [
                "rcNo",
                "chulNo",
                "rcDist",
                "age",
                "rating",
                "ord",
                "oddsRank",
                "s1fOrd",
                "g1fOrd",
            ]

            # 3. 데이터 클렌징 실행
            df = KRADataProcessor._apply_column_cleaning(
                df, float_cols, int_cols, is_entry_only
            )

            logger.debug(f"Successfully cleaned API results: {len(df)} rows")
            return df

        except Exception as e:
            logger.error(f"Failed to clean API results: {e}")
            raise ValueError(f"Data cleaning failed: {e}") from e

    @staticmethod
    def _apply_column_cleaning(
        df: pl.DataFrame,
        float_cols: List[str],
        int_cols: List[str],
        is_entry_only: bool,
    ) -> pl.DataFrame:
        """내부용: 수치형 컬럼 클렌징 로직 적용"""

        def cleanse_pattern(col_name: str) -> pl.Expr:
            return (
                pl.col(col_name)
                .cast(pl.String)
                .str.replace(r"\(.*\)", "")
                .str.strip_chars()
                .str.replace(r"[^-0-9.]", "")
            )

        exprs = []
        for col in float_cols:
            if col in df.columns:
                exprs.append(
                    cleanse_pattern(col)
                    .cast(pl.Float64, strict=False)
                    .fill_null(0.0)
                    .alias(col)
                )

        for col in int_cols:
            if col in df.columns:
                default_val = 99 if col == "ord" else 0
                if col == "ord" and is_entry_only:
                    exprs.append(pl.lit(99).alias(col))
                else:
                    exprs.append(
                        cleanse_pattern(col)
                        .cast(pl.Int64, strict=False)
                        .fill_null(default_val)
                        .alias(col)
                    )

        return df.with_columns(exprs)

    @staticmethod
    def calculate_track_bias(df: pl.DataFrame) -> pl.DataFrame:
        """당일 경주 결과를 바탕으로 트랙 바이어스(Standardized Time)를 계산합니다.

        Args:
            df: 입력 데이터프레임 (finish_time과 distance 컬럼 필요)

        Returns:
            pl.DataFrame: 표준화 시간 컬럼이 추가된 데이터프레임

        Raises:
            ValueError: 필요한 컬럼이 없는 경우
        """
        if (
            df.is_empty()
            or "finish_time" not in df.columns
            or "distance" not in df.columns
        ):
            logger.warning(
                "Required columns (finish_time, distance) not found for track bias calculation"
            )
            return df

        try:
            # 거리별 1위 평균 기록 계산
            # 1위 기록이 없는 경우(모두 실격 등)를 대비해 안전하게 처리
            winners = df.filter(pl.col("ord") == 1)
            if winners.is_empty():
                logger.warning("No winner records found for track bias calculation")
                return df.with_columns(pl.lit(1.0).alias("standardized_time"))

            bias_df = winners.group_by("distance").agg(
                pl.col("finish_time").mean().alias("avg_winner_time")
            )

            # 조인 및 표준화 시간 계산
            result_df = (
                df.join(bias_df, on="distance", how="left")
                .with_columns(
                    [
                        (pl.col("finish_time") / pl.col("avg_winner_time"))
                        .fill_null(1.0)
                        .alias("standardized_time")
                    ]
                )
                .drop("avg_winner_time")
            )

            logger.debug(f"Track bias calculated for {len(result_df)} records")
            return result_df

        except Exception as e:
            logger.error(f"Failed to calculate track bias: {e}")
            raise ValueError(f"Track bias calculation failed: {e}") from e
