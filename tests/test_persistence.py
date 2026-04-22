import sys
from pathlib import Path

# [v22.0] Bootstrap 환경 초기화 (Ruff E402 규격 준수)
sys.path.append(str(Path(__file__).resolve().parent.parent))
from core import bootstrap  # noqa: E402

bootstrap.initialize()

import os

import pytest

from core.persistence import PersistenceManager


def test_persistence_filename_generation_busan(clean_config):
    """부산(B) 트랙 코드 변환 및 파일명 생성 규칙 검증."""
    pm = PersistenceManager(base_path=clean_config.BASE_DATA_DIR)

    # 1. 부산(B_) 트랙 코드 인식 테스트
    filename = pm._get_filename("prelim", "20260402", "1", track="B_")
    assert filename == "20260402_B_r1_prelim.json"

    # 2. 부산 한글 트랙 코드 인식 테스트 (config.TRACK_PREFIX_MAP 지원 시)
    filename_kor = pm._get_filename("prelim", "20260402", "1", track="부산")
    assert filename_kor == "20260402_B_r1_prelim.json"


def test_persistence_save_load_data(clean_config):
    """데이터 저장 및 로드 기능의 무결성 검증."""
    pm = PersistenceManager(base_path=clean_config.BASE_DATA_DIR)
    test_data = {"horses": [{"no": "1", "name": "TestHorse"}]}
    date, rid = "20260402", "1"

    # 저장
    path = pm.save_stage_data("ingest", date, rid, test_data, track="S")
    assert os.path.exists(path)
    assert "20260402_S_r1_ingest.json" in path

    # 로드
    loaded_data = pm.load_stage_data("ingest", date, rid, track="S")
    assert loaded_data == test_data
    assert loaded_data["horses"][0]["no"] == "1"


def test_persistence_invalid_stage(clean_config):
    """잘못된 스테이지 입력 시 에러 처리 검증."""
    pm = PersistenceManager(base_path=clean_config.BASE_DATA_DIR)
    with pytest.raises(ValueError):
        pm.save_stage_data("invalid_stage", "20260402", "1", {})
