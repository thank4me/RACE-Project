# Module Context

데이터 수집(Fetch), 검증(Validate), 데이터베이스 적재(Ingest) 및 기계학습용 피처 가공(Preprocess)을 담당하는 데이터 레이어입니다.

# Tech Stack & Constraints

- Library: Pandas, Polars, requests, sqlite3.
- Database: SQLite (KRA_QUAD.db)

# Implementation Patterns

- 외부 KRA API 데이터를 수집할 경우, `fetch.py`에 정의된 병렬 수집 패턴을 재사용합니다.
- 복잡한 피처 변환 로직(Elo 전이, Interaction 피처 등)은 직접 구현하지 않고 `core` 디렉토리의 추출기를 가져와 활용합니다.

# Local Golden Rules

- Do: 데이터 전처리 시 `rcDate`, `meet`, `rcNo` 컬럼을 기준 키로 하여 반드시 데이터를 정렬하라. 시계열 전이에 치명적 오류를 방지한다.
- Do: NULL 값(결측치) 처리는 `COALESCE` 또는 pandas의 `fillna`로 안정성 있게 보완하라. 모델 편향을 방지하기 위함이다.
- Don't: API 호출 시 인증 키를 코드에 직접 쓰지 말고 환경변수나 파라미터를 통해 주입하라.
