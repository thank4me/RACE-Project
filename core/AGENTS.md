# Module Context

Elo 레이팅 시스템 계산기(`elo_pacer.py`)와 도메인 지식 기반 복합 피처 추출기(`feature_extractor.py`) 등, 성능 최적화가 필수적인 핵심 연산 코어 모듈입니다. 추후 Rust 기반 모듈 연동도 이 영역에서 이뤄집니다.

# Tech Stack & Constraints

- Language: Python 3.12 (차후 Rust C++ Extension 통합 구역)
- Memory: 대량의 시계열 순차 연산이 수행되므로 in-memory 캐시를 적극 활용합니다.

# Implementation Patterns

- 특정 경주마의 상태(Rating, Latent Ability, Uncertainty)는 객체 상태로 저장하지 않고, 순수 함수나 DB 조회 캐시를 통해 전이(Transition)시킵니다.
- `KRAFeatureExtractor` 내부에서 새로운 피처를 개발할 때, 기본값 세팅과 안전한 타입 변환(예: `parse_numeric`)을 거쳐 예외를 차단합니다.

# Local Golden Rules

- Do: 핵심 연산에 새로운 변수를 도입할 때는 반드시 기본값(Default)을 명시하여 계산 도중 None에 의한 크래시를 막아라.
- Don't: 코어 모듈 내부에서 직접 모델을 훈련하거나 API를 호출하지 마라. 철저히 '계산기' 역할에 집중하라.
