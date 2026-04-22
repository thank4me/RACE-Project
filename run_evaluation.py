import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "race_project" / "src"))

from race_project.modeling.train import load_trained_model
from race_project.modeling.evaluate import evaluate_model
from race_project.visualization.plot import visualize_results
import pandas as pd

print('✅ 모델 로딩중...')
model = load_trained_model()

print('✅ 데이터셋 로딩중...')
df = pd.read_parquet('data/05_model_input/final_dataset.parquet')

print('✅ 모델 평가중 (수정된 버그 반영)...')
results = evaluate_model(model, df, {})

print('✅ 리포트 그래프 생성중...')
visualize_results(results)

print('\n🎉 완료! 08_reporting 폴더에 모든 리포트가 갱신되었습니다.')