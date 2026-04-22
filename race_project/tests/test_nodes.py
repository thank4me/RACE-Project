import pytest
import pandas as pd
import numpy as np
from unittest.mock import MagicMock, patch
from race_project.nodes import (
    fetch_race_data_range,
    validate_ingestion_node,
    preprocess_data,
    train_model,
    evaluate_model,
    visualize_results
)

@pytest.fixture
def mock_race_df():
    """Provides a mock DataFrame mimicking processed race data."""
    return pd.DataFrame({
        "race_id": np.arange(20),
        "horse_id": np.arange(20),
        "result": [1, 0] * 10
    })

@patch("race_project.nodes.KRA_API_Client")
def test_fetch_race_data_range_success(mock_api_class):
    """Tests successful data fetching across multiple dates and meets."""
    mock_instance = mock_api_class.return_value
    mock_instance.get_race_results.return_value = [{"id": 1}]
    
    df = fetch_race_data_range("20240101", "20240101")
    
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 3  # Based on 3 locations (1, 2, 3)
    assert mock_instance.get_race_results.call_count == 3

def test_fetch_race_data_range_invalid_date():
    """Tests error handling for incorrect date formats."""
    df = fetch_race_data_range("invalid", "date")
    assert df.empty

@patch("race_project.nodes.rust_worker")
def test_validate_ingestion_node_integrity(mock_rust):
    """Tests validation logic based on rust_worker output."""
    # Case 1: Success
    mock_rust.check_data_sync.return_value = "✅ Data is synchronized"
    df = pd.DataFrame({"dummy": [1, 2]})
    assert validate_ingestion_node(df).equals(df)

    # Case 2: Integrity Error
    mock_rust.check_data_sync.return_value = "❌ Mismatch detected"
    with pytest.raises(ValueError, match="데이터 정합성 오류"):
        validate_ingestion_node(df)

def test_preprocess_data_logic(mock_race_df):
    """Tests feature engineering and missing value handling."""
    # Test empty dataframe behavior (should trigger dummy data)
    empty_df = pd.DataFrame()
    processed_empty = preprocess_data(empty_df)
    assert len(processed_empty) == 10
    
    # Test feature columns generation
    processed = preprocess_data(mock_race_df)
    expected_cols = ["race_horse_id", "race_id_squared", "race_horse_ratio", "race_horse_log"]
    for col in expected_cols:
        assert col in processed.columns

def test_train_model_execution(mock_race_df):
    """Tests if the model training returns a trained estimator."""
    processed_df = preprocess_data(mock_race_df)
    
    # Mock GridSearchCV to avoid heavy computation during unit testing
    with patch("race_project.nodes.GridSearchCV") as mock_grid:
        mock_search = mock_grid.return_value
        mock_search.best_estimator_ = MagicMock()
        mock_search.best_params_ = {"n_estimators": 50}
        mock_search.best_score_ = 0.95
        
        model = train_model(processed_df)
        assert model is not None
        mock_search.fit.assert_called_once()

def test_evaluate_model_metrics(mock_race_df):
    """Tests calculation of performance metrics dictionary."""
    processed_df = preprocess_data(mock_race_df)
    mock_model = MagicMock()
    
    # Mock predictions to return expected shapes
    mock_model.predict.return_value = processed_df["result"].values
    mock_model.predict_proba.return_value = np.column_stack([
        1 - processed_df["result"].values,
        processed_df["result"].values
    ])
    
    metrics = evaluate_model(mock_model, processed_df)
    
    assert "accuracy" in metrics
    assert "f1_score" in metrics
    assert "confusion_matrix" in metrics
    assert metrics["accuracy"] == 1.0  # Perfect prediction in this mock

@patch("matplotlib.pyplot.savefig")
@patch("seaborn.heatmap")
@patch("seaborn.barplot")
def test_visualize_results_files(mock_barplot, mock_heatmap, mock_savefig):
    """Tests if visualization functions trigger file saving operations."""
    results = {
        "accuracy": 0.9,
        "f1_score": 0.85,
        "report": {"1": {"f1-score": 0.8}, "accuracy": 0.9},
        "confusion_matrix": np.array([[5, 0], [0, 5]]),
        "roc_auc": 0.95,
        "precision": np.array([0, 1]),
        "recall": np.array([1, 0])
    }
    
    visualize_results(results)
    
    # Ensure all 4 plots are attempted to be saved
    assert mock_savefig.call_count == 4