import sys
from pathlib import Path

# [v22.0] Bootstrap 환경 초기화 (Ruff E402 규격 준수)
sys.path.append(str(Path(__file__).resolve().parent.parent))
from core import bootstrap  # noqa: E402

bootstrap.initialize()

import os

import pytest

from core import config


@pytest.fixture(scope="session")
def test_data_dir(tmp_path_factory):
    """테스트용 격리 데이터 디렉토리 생성."""
    tmp_dir = tmp_path_factory.mktemp("kra_test_data")
    # 임시 디렉토리에 필요한 구조 생성
    for stage in [
        "ingest",
        "prelim",
        "update",
        "final",
        "settlement",
        "snapshots",
        "reports",
        "archive",
    ]:
        os.makedirs(tmp_dir / stage, exist_ok=True)
    return str(tmp_dir)


@pytest.fixture
def clean_config(test_data_dir, monkeypatch):
    """config의 경로를 테스트용 임시 디렉토리로 패치."""
    monkeypatch.setattr(config, "BASE_DATA_DIR", test_data_dir)
    monkeypatch.setattr(config, "REPORT_DIR", "reports")
    monkeypatch.setattr(config, "SNAPSHOT_DIR", "snapshots")
    return config
