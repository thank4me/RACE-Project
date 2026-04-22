"""
데이터 수집 파이프라인 정의

KRA Open API로부터 레이스 결과 데이터를 수집하고
데이터베이스에 저장하는 파이프라인을 구성합니다.
"""
from typing import Any

from kedro.pipeline import Pipeline, node, pipeline

from .nodes import fetch_race_data, save_to_database


def create_pipeline(**kwargs: dict[str, Any]) -> Pipeline:
    """
    데이터 수집 파이프라인 팩토리 함수

    구성 요소:
    1. API 호출 노드: 지정된 기간의 레이스 데이터 수집
    2. 데이터베이스 저장 노드: 수집된 데이터를 SQLite에 저장

    Returns:
        구성된 Kedro Pipeline 인스턴스
    """
    return pipeline(
        [
            node(
                func=fetch_race_data,
                inputs=["params:dates.start", "params:dates.end"],
                outputs="raw_race_results",
                name="fetch_race_data_node",
                tags=["data_collection", "api", "fetch"]
            ),
            node(
                func=save_to_database,
                inputs=["raw_race_results", "params:database_path"],
                outputs=None,
                name="save_to_database_node",
                tags=["data_collection", "database", "persistence"]
            ),
        ],
        namespace="data_collection",
        tags=["data_collection"]
    )
