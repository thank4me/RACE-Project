#!/usr/bin/env python3
"""
고급 피처 계산 테스트 스크립트
"""

import sys
from pathlib import Path

# 프로젝트 루트 경로 설정
root_path = Path(__file__).resolve().parent
sys.path.append(str(root_path))

from core.db_helper import KRA_DB_Helper
from core.feature_extractor import KRAFeatureExtractor


def test_feature_extractor():
    """고급 피처 계산 테스트"""
    print("=== Testing Advanced Feature Extractor ===")

    # 데이터베이스 연결
    db = KRA_DB_Helper()
    extractor = KRAFeatureExtractor(db)

    # 테스트 데이터를 위한 샘플 경주 데이터
    sample_race_data = {
        "hr_no": "000001",  # 테스트 마필 번호
        "jk_no": "000001",  # 테스트 기수 번호
        "tr_no": "000001",  # 테스트 조교사 번호
        "race_date": "20260412",
        "track_code": "S",
        "distance": 1200,
        "moisture": 8.5,
        "elo_rating": 1600,
        "recent_avg_rank": 3.5,
    }

    # 모든 엔트리 데이터 (경쟁력 지수 계산용)
    all_entries = [sample_race_data]  # 실제로는 모든 참가 마필 데이터

    try:
        # 고급 피처 계산
        print("\nCalculating advanced features...")
        features = extractor.build_advanced_features(sample_race_data, all_entries)

        print("\n✅ Advanced Features Calculated Successfully:")
        for feature_name, feature_value in features.items():
            print(f"  {feature_name}: {feature_value}")

        # 기본 피처도 테스트
        print("\nCalculating basic features...")
        basic_features = extractor.build_race_features(
            sample_race_data["hr_no"],
            sample_race_data["jk_no"],
            sample_race_data["tr_no"],
            sample_race_data["race_date"],
        )

        print("\n✅ Basic Features Calculated Successfully:")
        for feature_name, feature_value in basic_features.items():
            print(f"  {feature_name}: {feature_value}")

        print("\n🎉 All feature extraction tests passed!")
        return True

    except Exception as e:
        print(f"\n❌ Error during feature extraction: {e}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_feature_extractor()
    sys.exit(0 if success else 1)
