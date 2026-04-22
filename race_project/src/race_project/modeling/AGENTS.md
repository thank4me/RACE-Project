# Module Context

경마 예측 인공지능(LightGBM Ranker)의 파라미터 튜닝, 모델 학습, 결과 평가 및 베팅 시뮬레이션을 수행하는 머신러닝 레이어입니다.

# Tech Stack & Constraints

- Library: LightGBM, Optuna, scikit-learn, matplotlib (koreanize-matplotlib).
- Metric: NDCG@4, Top-3 입상률(Hit Rate), 보험성 베팅 수익률(Insurance).

# Implementation Patterns

- 시계열 검증(Walk-Forward Validation) 패턴을 적용하여, 과거 데이터로 모델을 학습시키고 미래 데이터로 평가하도록 합니다.
- Optuna 하이퍼파라미터 튜닝 로직은 공통 함수로 분리하여 중복 실행되지 않게 합니다.

# Local Golden Rules

- Do: 데이터 프레임에 추가된 새로운 피처가 있을 경우, 반드시 `train.py` 내부의 사용 피처 리스트(MODEL_FEATURES) 및 `preprocess.py`의 데이터 세트 로드 부분에 추가하여 피처 누락이 발생하지 않도록 확인하라.
- Do: 베팅 시각화 및 플롯 생성 시 `bbox_inches="tight"`에 의한 Decompression Bomb 오류를 막기 위해, 값(수치)을 그릴 땐 축 스케일을 준수하라.
- Don't: 시각화 로직에서 폰트 설정 시 seaborn 스타일을 덮어씌우지 마라.
