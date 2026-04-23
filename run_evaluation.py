import argparse
import logging
import pickle
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent / "race_project" / "src"))

from race_project.modeling.evaluate import evaluate_model
from race_project.modeling.train import train_model
from race_project.visualization.plot import visualize_results

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Argument parser for CLI
parser = argparse.ArgumentParser(description='RACE Model v8.2 Evaluation')
parser.add_argument('--split-date', type=str, default='20260415',
                    help='Test split date in YYYYMMDD format (default: 20260415)')
args = parser.parse_args()

# [v8.2] 데이터셋 자동 탐색: final_dataset -> preprocessed_data -> 직접 DB 로드 순
DATA_CANDIDATES = [
    Path("race_project/data/05_model_input/final_dataset.parquet"),
    Path("race_project/data/03_primary/preprocessed_data.parquet"),
]

df = None
for candidate in DATA_CANDIDATES:
    if candidate.exists():
        logger.info(f'[v8.2] 데이터셋 로딩: {candidate}')
        df = pd.read_parquet(candidate)
        break

if df is None:
    logger.error("[v8.2] 평가용 데이터셋을 찾을 수 없습니다.")
    logger.error("  다음 경로 중 하나에 데이터가 필요합니다:")
    for c in DATA_CANDIDATES:
        logger.error(f"    - {c}")
    logger.error("  Kedro 파이프라인을 먼저 실행:")
    logger.error("    cd race_project && uv run kedro run")
    sys.exit(1)

logger.info(f'  로드 완료: {len(df):,}건, 컬럼: {len(df.columns)}개')

# result 컬럼이 없으면 LambdaRank 레이블 생성 (preprocessed_data인 경우)
if 'result' not in df.columns and 'ord' in df.columns:
    logger.info("  LambdaRank 레이블(result) 생성: max(0, 5 - ord)")
    ord_num = pd.to_numeric(df['ord'], errors='coerce').fillna(99).astype(int)
    df['result'] = ord_num.apply(lambda x: max(0, 5 - x))

# 학습/검증 분할
split_date = args.split_date
train_df = df[df['rcDate'] < split_date].reset_index(drop=True)
test_df = df[df['rcDate'] >= split_date].reset_index(drop=True)
logger.info(f'  Split date: {split_date}')
logger.info(f'  학습: {len(train_df):,}건 / 검증: {len(test_df):,}건')

if len(train_df) == 0 or len(test_df) == 0:
    logger.error("  학습/검증 분할 후 데이터가 없습니다. split_date를 확인하세요.")
    sys.exit(1)

model_params = {
    "train_end_date": split_date,
    "val_end_date": df['rcDate'].max(),
    "test_start_date": split_date,
    "weight_scheme": "exponential",
    "weight_half_life_days": 365,
    "optuna_trials": 50,
    "optuna_timeout_sec": 600,
}

logger.info('[v8.2] 모델 학습중 (개선된 LambdaRank 레이블 + 정리된 피처)...')
model = train_model(train_df, model_params)

logger.info('[v8.2] 모델 평가중 (검증 데이터)...')
results = evaluate_model(model, test_df, model_params)

logger.info('[v8.2] 리포트 그래프 생성중...')
visualize_results(results)

# 모델 저장
model_path = Path('race_project/data/06_models/trained_model_v82.pkl')
model_path.parent.mkdir(parents=True, exist_ok=True)
with open(model_path, 'wb') as f:
    pickle.dump(model, f)
logger.info(f'  모델 저장 완료: {model_path}')

logger.info('\n[v8.2] 완료! 08_reporting 폴더에 모든 리포트가 갱신되었습니다.')
