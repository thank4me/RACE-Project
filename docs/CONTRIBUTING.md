# 🌌 Antigravity OS: Core Development Principles & Guide (v7.0 - Rust+Kedro)

이 문서는 **Antigravity OS** 프레임워크와 **KRA QUAD** 개발 가이드를 통합한 표준 기여 지침입니다. 모든 개발자는 본 가이드의 **DAI 프레임워크**와 **코드 품질 강제 규정**을 엄격히 준수해야 합니다. v7.0에서는 **Rust 고성능 워커**와 **Kedro 데이터 파이프라인**을 도입하여 시스템 아키텍처를 현대화했습니다.

---

## 🧠 1. 시스템 재단 및 논리 엔진 (Foundation & DAI)

- **Hybrid Architecture**: Rust 고성능 워커 + Python ML 레이어 + Kedro 데이터 파이프라인의 3층 구조
- **Resource Guard**: i5-6600 (쿼드코어) 환경에 최적화된 원자 단위 분산 실행을 지향하며, Rust 워커는 성능 크리티컬 섹션을 담당합니다.
- **DAI 프레임워크**: 모든 작업은 **[D] 분해** (Rust 병렬 처리), **[A] 분석** (Python/Kedro 검증), **[I] 통합** (하이브리드 통합)의 단계를 거칩니다.
- **RCA 의무화**: 분석 실패 시 3줄 이내의 **Root Cause Analysis(RCA)** 작성이 필수이며, Rust/Python 경계면 에러 시 상세 로그 포함해야 합니다.

---

## 🏇 2. KRA 경마 AI 특정 규범 (Project Specifics)

- **Pure Physics First**: 마필 체중, 함수율 등 물리적 팩터를 최우선으로 고려합니다.
- **Hybrid Performance (Rust + Python + Kedro)**:
  - **성능부**: Rust 워커가 데이터 검증, 피처 계산 등 CPU 집약적 연산을 담당합니다.
  - **제어부**: Python 3.12.10 + Kedro 파이프라인이 데이터 흐름 및 ML 학습을 관리합니다.
  - **연산부**: 칼만 필터, Elo 레이팅 등 복잡한 수치 연산은 Rust로 최적화됩니다.
- **Persistence**: 대규모 시계열 데이터는 **SQLite + TimescaleDB**를 사용하여 관리하며, `race_date` 기준 하이퍼테이블을 생성합니다.
- **Config over Code**: 모든 엔진 상수는 `configs/` JSON 파일을 통해 동적으로 관리하며 하드코딩을 금지합니다.
- **Feature Expansion**: v7.0부터 88개 피처(기본 28개 + 랭크 30개 + 상호작용 30개) + Rust 최적화 피처 12개 지원을 기본으로 합니다.
- **Pipeline Standard**: 모든 데이터 처리는 Kedro 파이프라인을 통해 표준화되어야 합니다.

---

## 🛠️ 3. 코딩 및 품질 보증 표준 (Lint & Format)

모든 기여자는 **Zed 에디터** 등에서 다음의 정적 분석 도구를 필수적으로 통과해야 합니다.

### 💻 구현 가이드라인

- **20-Line Rule**: 각 함수는 단일 논리를 수행하며 **20라인** 이내로 제한됩니다.
- **Type Safety**: 모든 함수에 **Type Hint**를 적용하고 `mypy` 검사를 통과해야 합니다.
- **Documentation**: 모든 함수와 클래스에는 **Google Style Docstring**을 적용합니다.
- **Rust-Python Boundary**: Rust 함수 호출 시 PyO3 인터페이스 명시적으로 문서화해야 합니다.
- **Kedro Convention**: 모든 데이터 처리 노드는 Kedro 파이프라인 규칙 준수해야 합니다.

### 🚨 코드 오디트 (Code Audit)

**코드를 수정한 후에는 반드시 아래 명령어를 실행하여 품질을 검증해야 합니다:**

1.  `ruff check --fix`: 스타일 및 린트 에러 자동 수정
2.  `ruff format`: 코드 포맷팅 일괄 적용
3.  `cargo test` (Rust 워커 변경 시): Rust 단위 테스트 실행
4.  `pytest`: 신규 로직의 단위 테스트 통과 확인
5.  `maturin develop` (Rust 변경 시): Rust-Python 바인딩 재빌드

---

## 🛡️ 4. 운영 및 보안 지침 (The Harness)

- **Zero Hardcoding**: API 키 등 민감 정보는 반드시 `.env` 환경 변수를 사용합니다.
- **3-Strike Rule**: 실행 실패 3회 반복 시 즉시 프로세스를 중단하고 한국어로 Root Cause를 보고합니다.
- **Async First**: 파일 I/O 및 API 요청 시 `async/await`를 사용하여 시스템 프리징을 방지합니다.
- **Rust Memory Safety**: Rust 워커에서는 메모리 안전성을 보장하기 위해 `unsafe` 코드 사용을 금지합니다.
- **Kedro Environment**: 모든 파이프라인은 `local`, `dev`, `prod` 환경별로 분리되어야 합니다.

---

### 🚦 최종 기여 체크리스트

- [ ] `ruff check` 및 `ruff format` 실행 완료
- [ ] 모든 함수에 Type Hint 및 Google Style Docstring 적용
- [ ] Rust-Python 경계면 함수에 PyO3 인터페이스 문서화
- [ ] Kedro 파이프라인 규칙 준수 (`catalog.yml`, `pipeline.py`)
- [ ] Rust 워커 변경 시 `cargo test` 및 `maturin develop` 실행
- [ ] 병목 구간 Rust 최적화 및 i5-6600 환경 성능 확인
- [ ] `kedro run --pipeline=validation`으로 데이터 정합성 검증
- [ ] `.env` 및 `configs/` 활용 여부 확인 (하드코딩 제거)
- [ ] 100개 피처(기본 28개 + 랭크 30개 + 상호작용 30개 + Rust 12개) 통합 테스트 확인
- [ ] 고급 페이스 분석 및 상호작용 피처 모델링 검증
- [ ] 환경별 테스트 (`local`, `dev` 환경에서 검증)
