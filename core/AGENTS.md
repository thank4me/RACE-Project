# Module Context

Elo 레이팅 시스템 계산기(`elo_pacer.py`)와 도메인 지식 기반 복합 피처 추출기(`feature_extractor.py`) 등, 성능 최적화가 필수적인 핵심 연산 코어 모듈입니다. Rust ONNX Inference Worker(`rust_worker`)와의 연동이 완료되어 고속 추론 경로가 활성화되었습니다.

# Tech Stack & Constraints

- Language: Python 3.12 + Rust (PyO3 extension via `rust_worker`)
- Memory: 대량의 시계열 순차 연산이 수행되므로 in-memory 캐시를 적극 활용합니다.
- Inference: LightGBM 모델은 ONNX로 변환 후 `rust_worker.ONNXModel`에서 로드 및 추론

# Implementation Patterns

- 특정 경주마의 상태(Rating, Latent Ability, Uncertainty)는 객체 상태로 저장하지 않고, 순수 함수나 DB 조회 캐시를 통해 전이(Transition)시킵니다.
- `KRAFeatureExtractor` 내부에서 새로운 피처를 개발할 때, 기본값 세팅과 안전한 타입 변환(예: `parse_numeric`)을 거쳐 예외를 차단합니다.
- `ONNXModel` 사용 패턴: Python에서 `from rust_worker import ONNXModel; model = ONNXModel("model.onnx")`로 로드 후 `model.predict(features)` 호출. 입력은 `Vec<f32>` 형태의 1차원 리스트.

# Local Golden Rules

- Do: 핵심 연산에 새로운 변수를 도입할 때는 반드시 기본값(Default)을 명시하여 계산 도중 None에 의한 크래시를 막아라.
- Don't: 코어 모듈 내부에서 직접 모델을 훈련하거나 API를 호출하지 마라. 철저히 '계산기' 역할에 집중하라.
