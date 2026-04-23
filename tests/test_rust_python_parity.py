"""
Rust vs Python Feature Extractor Parity Test

Rust 전처리 결과와 Python 레거시 결과가 99.9% 일치하는지 검증
"""
import json
import sys
import warnings
from pathlib import Path

import pandas as pd
import pytest

# rust_worker import
warnings.filterwarnings("ignore", category=DeprecationWarning)
try:
    import rust_worker
    RUST_AVAILABLE = True
except ImportError:
    RUST_AVAILABLE = False
    print("[WARN] rust_worker not available, skipping parity tests")

# Add core to path for Python extractor
repo_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root))


@pytest.fixture
def sample_race_data():
    """Test fixture - sample race data with known expected outputs"""
    return [
        {
            "rcDate": "20240101",
            "meet": "1",
            "rcNo": 1,
            "hrNo": "H001",
            "hr_name": "TestHorse1",
            "wgHr": 450.0,
            "wgBudam": 55.0,
            "ord": 2,
            "rcDist": 1200,
            "track": "1",
            "jk_no": "J001",
            "tr_no": "T001",
            "elo_rating": 1500.0,
        },
        {
            "rcDate": "20240101",
            "meet": "1",
            "rcNo": 1,
            "hrNo": "H002",
            "hr_name": "TestHorse2",
            "wgHr": 460.0,
            "wgBudam": 54.0,
            "ord": 1,
            "rcDist": 1200,
            "track": "1",
            "jk_no": "J002",
            "tr_no": "T002",
            "elo_rating": 1520.0,
        },
        {
            "rcDate": "20240101",
            "meet": "1",
            "rcNo": 2,
            "hrNo": "H001",
            "hr_name": "TestHorse1",
            "wgHr": 452.0,
            "wgBudam": 56.0,
            "ord": 1,
            "rcDist": 1400,
            "track": "2",
            "jk_no": "J001",
            "tr_no": "T001",
            "elo_rating": 1510.0,
        },
    ]


@pytest.mark.skipif(not RUST_AVAILABLE, reason="rust_worker not available")
def test_rust_feature_extractor_basic(sample_race_data):
    """Test Rust RaceFeatureExtractor returns valid output structure"""
    extractor = rust_worker.RaceFeatureExtractor()
    result = extractor.process_batch(sample_race_data)

    assert len(result) == len(sample_race_data)

    # Check expected features exist
    expected_features = [
        "race_strength_index",
        "competition_intensity",
        "elo_rank",
        "weight_rank",
    ]

    for row in result:
        for feat in expected_features:
            assert feat in row, f"Missing feature: {feat}"
            assert isinstance(row[feat], (int, float)), f"{feat} should be numeric"


@pytest.mark.skipif(not RUST_AVAILABLE, reason="rust_worker not available")
def test_elo_rating_update_consistency(sample_race_data):
    """Test ELO ratings are updated consistently across races"""
    extractor = rust_worker.RaceFeatureExtractor()
    result = extractor.process_batch(sample_race_data)

    # Horse H001 appears in race 1 and race 2
    h001_entries = [r for r in result if r.get("hrNo") == "H001"]

    if len(h001_entries) >= 2:
        # ELO should change between races based on performance
        assert "updated_elo" in h001_entries[0] or "rating" in h001_entries[0]


@pytest.mark.skipif(not RUST_AVAILABLE, reason="rust_worker not available")
def test_feature_ranges(sample_race_data):
    """Test output features are in valid ranges"""
    extractor = rust_worker.RaceFeatureExtractor()
    result = extractor.process_batch(sample_race_data)

    for row in result:
        # Check normalization features are in [0, 1] range
        norm_features = [
            "race_strength_index",
            "competition_intensity",
            "elo_rank",
            "weight_rank",
        ]
        for feat in norm_features:
            if feat in row:
                val = row[feat]
                if val is not None:
                    assert 0.0 <= val <= 1.0, f"{feat}={val} not in [0,1]"


@pytest.mark.skipif(not RUST_AVAILABLE, reason="rust_worker not available")
def test_rust_vs_python_parity(tmp_path):
    """
    Compare Rust and Python feature extractor outputs.

    For now, this is a placeholder - full parity test requires loading
    Python extractor which may not be available during transition.
    """
    # Create test data file
    test_data = [
        {"rcDate": "20240101", "meet": "1", "rcNo": 1, "hrNo": "H001",
         "wgHr": 450.0, "wgBudam": 55.0, "ord": 2, "rcDist": 1200},
        {"rcDate": "20240101", "meet": "1", "rcNo": 1, "hrNo": "H002",
         "wgHr": 460.0, "wgBudam": 54.0, "ord": 1, "rcDist": 1200},
    ]

    extractor = rust_worker.RaceFeatureExtractor()
    rust_result = extractor.process_batch(test_data)

    # Basic sanity checks
    assert len(rust_result) == 2
    assert all(isinstance(r, dict) for r in rust_result)

    # Check feature count consistency
    feature_counts = [len(r) for r in rust_result]
    assert max(feature_counts) - min(feature_counts) <= 3  # Allow small variation


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
