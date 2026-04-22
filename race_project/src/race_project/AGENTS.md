# Module Context

Kedro 파이프라인의 최상위 설정 및 레지스트리 영역입니다. `pipeline.py`, `pipeline_registry.py` 등 전체 노드들의 파이프라인 연결과 실행 순서를 정의합니다.

# Tech Stack & Constraints

- Library: Kedro, Python 3.12.
- Data Catalog: `conf/base/catalog.yml` 및 `conf/base/parameters.yml` 설정 파일과 강한 의존성을 가집니다.

# Implementation Patterns

- 파이프라인 노드는 반드시 독립적으로 실행 가능한 함수(Pure Function 선호) 형태로 구성합니다.
- 데이터 레이어 태그(수집, 중간, 가공, 모델 등)를 `tags` 옵션에 명시하여 실행 제어를 용이하게 합니다.

# Local Golden Rules

- Do: 파이프라인 노드를 새로 추가할 때 반드시 입출력 카탈로그 키를 명시적으로 등록하라.
- Don't: 파이프라인 레지스트리 파일 내부에서 직접 데이터베이스 쿼리를 실행하거나 데이터를 조작하지 마라.
