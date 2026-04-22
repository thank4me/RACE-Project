from kedro.pipeline import Pipeline, node, pipeline
from .data.fetch import fetch_race_data_range, merge_raw_results
from .data.validate import validate_ingestion_node
from .modeling.ingest import ingest_to_db
from .data.preprocess import preprocess_data
from .nodes.preprocess_split import preprocess_and_split_node
from .modeling.train import train_model
from .modeling.evaluate import evaluate_model
from .visualization.plot import visualize_results


def create_pipeline() -> Pipeline:
    return pipeline(
        [
            # 📥 데이터 수집 레이어
            node(
                func=fetch_race_data_range,
                inputs=[
                    "params:start_date",
                    "params:end_date",
                    "params:force_fetch",
                    "params:data_schema",
                    "params:database_path"
                ],
                outputs="raw_race_results",
                name="fetch_race_data_node",
                tags=["collection", "fetch", "api"],
            ),
            node(
                func=merge_raw_results,
                inputs="raw_race_results",
                outputs="merged_raw_results",
                name="merge_raw_node",
                tags=["collection"],
            ),
            
            # ✅ 검증 레이어
            node(
                func=validate_ingestion_node,
                inputs=["merged_raw_results", "params:data_schema"],
                outputs="validated_data",
                name="rust_validate_node",
                tags=["validation", "rust"],
            ),
            
            # 💾 영속화 레이어
            node(
                func=ingest_to_db,
                inputs=[
                    "validated_data",
                    "params:data_schema",
                    "params:database_path"
                ],
                outputs="db_ingested_data",
                name="db_ingest_node",
                tags=["persistence", "database"],
            ),
            
            # 🔧 피쳐 엔지니어링 레이어 - ✅ Rust Batch 가속 완전 적용
            node(
                func=preprocess_and_split_node,
                inputs=["db_ingested_data", "params:split_date"],
                outputs=["train_dataset", "validation_dataset"],
                name="rust_preprocess_split_node",
                tags=["preprocessing", "physical_decoupling", "rust"],
            ),
            
            # 🤖 모델링 레이어 - 학습 전용 파이프라인
            node(
                func=train_model,
                inputs=["train_dataset", "params:model_params"],
                outputs="trained_model",
                name="heavy_training_node",
                tags=["modeling", "train", "gpu"],
            ),
            
            # ✅ 독립 검증 파이프라인 - 학습된 모델과 검증 데이터만 사용
            node(
                func=evaluate_model,
                inputs=["trained_model", "validation_dataset", "params:model_params"],
                outputs="evaluation_results",
                name="independent_evaluation_node",
                tags=["modeling", "evaluation", "isolation"],
            ),
            
            # 📊 리포트 레이어
            node(
                func=visualize_results,
                inputs="evaluation_results",
                outputs=None,
                name="visualize_results_node",
                tags=["reporting", "visualization"],
            ),
        ]
    )
