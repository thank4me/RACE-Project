"""Project pipelines registry.

Manages registration and discovery of all Kedro pipelines within the project.
Follows Kedro 0.19+ best practices for pipeline organization.
"""

from __future__ import annotations

from typing import Final

from kedro.pipeline import Pipeline

from .pipeline import create_pipeline


# Pipeline name constants - type safe, searchable, no magic strings
DEFAULT_PIPELINE: Final[str] = "__default__"
DATA_COLLECTION_PIPELINE: Final[str] = "data_collection"
MODEL_TRAINING_PIPELINE: Final[str] = "train"
EVALUATION_PIPELINE: Final[str] = "evaluate"
FULL_RUN_PIPELINE: Final[str] = "full"


def register_pipelines() -> dict[str, Pipeline]:
    """Register all available project pipelines.

    Returns:
        Mapping from unique pipeline identifiers to Pipeline instances.
        Pipelines can be executed via `kedro run --pipeline <name>`.

    Available pipelines:
        __default__: Standard end-to-end processing pipeline
    """
    pipelines = {}

    # Register default pipeline with explicit error handling
    try:
        default_pipeline = create_pipeline()
        pipelines[DEFAULT_PIPELINE] = default_pipeline
    except Exception as exc:
        raise RuntimeError(f"Failed to initialize default pipeline: {exc}") from exc

    # ✅ Ready for future pipeline extensions (no changes to function structure needed)
    # pipelines[DATA_COLLECTION_PIPELINE] = create_data_collection_pipeline()
    # pipelines[MODEL_TRAINING_PIPELINE] = create_training_pipeline()
    # pipelines[FULL_RUN_PIPELINE] = pipelines[DATA_COLLECTION_PIPELINE] + pipelines[MODEL_TRAINING_PIPELINE]

    return pipelines