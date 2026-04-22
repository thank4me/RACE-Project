# Kedro Pipelines
from .data_collection.pipeline import create_pipeline as create_data_collection_pipeline

__all__ = ["create_data_collection_pipeline"]