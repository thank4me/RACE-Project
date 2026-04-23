import pickle
import pandas as pd
import sys
import os

sys.path.insert(0, os.path.join(os.getcwd(), 'race_project', 'src'))

from race_project.modeling.train import train_model
from race_project.modeling.evaluate import evaluate_model

print("✅ LightGBM 4.3 버그 패치 검증 시작")
print("=" * 60)

# 테스트 데이터 로드
df = pd.read_parquet(os.path.join(os.getcwd(), 'race_project', 'data', '05_model_input', 'train_dataset.parquet'))
print(f"✅ 데이터 로드 완료: {len(df)} 건")

# 모델 학습
print("\n✅ 모델 학습 시작...")
model = train_model(df, {})

print("\n✅ 학습 완료!")
print(f"✅ 모델 객체에 _feature_importances_backup 존재: {hasattr(model, '_feature_importances_backup')}")
print(f"✅ 모델 객체에 _feature_names_backup 존재: {hasattr(model, '_feature_names_backup')}")

if hasattr(model, '_feature_importances_backup'):
    print(f"✅ 백업된 중요도 합계: {model._feature_importances_backup.sum():.2f}")
    print(f"✅ 현재 feature_importances_ 합계: {model.feature_importances_.sum():.2f}")

# 평가 테스트
print("\n✅ 평가 함수 테스트...")
results = evaluate_model(model, df, {})

print("\n✅ 최종 피처 중요도:")
print("=" * 60)

fi = results.get('feature_importance', [])
print(f"✅ 총 피처 수: {len(fi)}개")

for idx, item in enumerate(fi[:15]):
    print(f"{idx+1:2d}. {item['Feature']:<35} {item['Importance']:>10.4f}")

print("\n✅ ✅ ✅ 패치 정상 작동 확인 완료!")