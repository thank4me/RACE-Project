# KRA AI System Architecture Blueprint (v28.x Hybrid)

## 1. Architecture Principles

1. **Hybrid-by-design**: Python(도메인 로직) + Rust(고성능 검증/연산) + Kedro(파이프라인 표준화)를 함께 사용합니다.
2. **Pipeline-first operations**: 공식 실행 경로는 `race_project` Kedro 파이프라인으로 단일화합니다.
3. **Data integrity first**: 수집/검증/적재 각 단계에서 무결성 체크를 통과한 데이터만 학습에 반영합니다.
4. **Stable persistence**: SQLite(`db/KRA_QUAD.db`)를 단일 소스로 유지하고 v28 4-Layer 구조를 사용합니다.

## 2. Official Runtime Path

- **Official path**: `race_project`
- **Legacy helper path**: `scripts/` (점진 이관 대상)

> 운영 문서, 실행 명령, CI 기준은 `race_project`를 기준으로 유지합니다.

## 3. Hybrid Pipeline Flow

```mermaid
flowchart TD
  apiFetch[KRAOpenAPI] --> rawData[raw_race_results]
  rawData --> rustValidate[rustIntegrityValidation]
  rustValidate --> kedroValidate[kedroValidationNode]
  kedroValidate --> preprocess[preprocessAndFeatureNode]
  preprocess --> sqliteStore[sqlite4LayerStore]
  sqliteStore --> trainRanker[trainRankerNode]
  trainRanker --> evalGate[evaluationGate]
  evalGate --> reports[reportsAndArtifacts]
```

## 4. Core Components

| Layer | Path | Responsibility |
| :--- | :--- | :--- |
| Pipeline | `race_project/src/race_project/pipeline.py` | Kedro 노드 흐름 정의 |
| Nodes | `race_project/src/race_project/nodes.py` | 수집/검증/전처리/학습/평가 |
| Config | `race_project/conf/base/parameters.yml` | 날짜 범위 및 실행 파라미터 |
| Catalog | `race_project/conf/base/catalog.yml` | 데이터셋 입출력 정의 |
| Core API | `core/api_client.py` | KRA OpenAPI 호출 및 응답 복원 |
| DB Interface | `core/db_helper.py` | SQLite 4-Layer 입출력 |
| Model Train | `scripts/training/train_ranker.py` | v28 랭커 학습/리포트(과도기 공존) |

## 5. Database and Model Boundaries

- **Database**: `db/KRA_QUAD.db`
- **Core Fact Tables**: `races`, `race_entries`, `race_results`
- **Feature Tables**: `entry_ability_features`, `entry_synergy_context`, `entry_ranking_stats`
- **Model Artifacts**: `models/*.pkl`
- **Runtime Reports**: `reports/*.md`

## 6. Environment & Maintenance

1.  **Virtual Environment**: `uv`를 통한 고성능 의존성 관리 (`.venv`).
2.  **Maintenance**: `recover_ghost_races_from_api_214.py`를 통한 정기적 데이터 복구 및 `cleanup` (Ghost Race 정제).
3.  **Data Quality**: `API4_3` 캐시 로컬 파싱을 통한 함수율/마체중 밀도 100% 유지.

## 7. Operational Notes

- Windows 인코딩(`cp949`, `utf-8`) 혼재를 전제로 방어적 파싱을 유지합니다.
- `scripts/`는 즉시 제거하지 않고, `race_project` 중심 운영으로 점진 이관합니다.
- 무결성 실패 시 학습 단계로 진행하지 않는 게이트를 기본 원칙으로 둡니다.

---

**Managed by Antigravity AI Engine Division**  
**Updated**: 2026-04-20 (v28 uv alignment, Data Hardening)

