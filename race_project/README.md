# 🏗️ race_project (Core Ingestion & Modeling Pipeline)

[![Powered by Kedro](https://img.shields.io/badge/powered_by-kedro-ffc900?logo=kedro)](https://kedro.org)

`race_project`는 KRA Horse Racing AI의 공식 런타임 경로입니다. 본 프로젝트는 데이터 수집부터 모델 시각화까지의 전 과정을 **7단계의 정형화된 파이프라인**으로 관리합니다.

---

## 🛠️ Operations (uv-based)

프로젝트의 모든 실행은 `uv` 가상환경 내에서 수행되어야 합니다.

### 1. 의존성 설치 및 업데이트
```powershell
# pyproject.toml 기반 환경 동기화
uv sync
```

### 2. 전체 파이프라인 실행
```powershell
# 기본 실행 (parameters.yml 설정 기준)
uv run --python 3.12.10 kedro run

# 특정 기간 데이터 수집 및 업데이트 (PowerShell/CMD)
uv run --python 3.12.10 kedro run --params "start_date=20260418,end_date=20260419"
```

---

## 🛣️ Pipeline Architecture

파이프라인은 다음과 같은 핵심 노드로 구성되어 있습니다:

1.  **`fetch_race_data_node`**: KRA OpenAPI에서 지정된 기간의 경주/결과 데이터를 수집합니다.
2.  **`save_to_database_node`**: 수집된 Raw 데이터를 `db/KRA_QUAD.db`에 정규화하여 적재합니다.
3.  **`validate_ingestion_node`**: 데이터 누락 및 논리적 오류를 검증합니다. (Rust 모듈 연동 가능)
4.  **`preprocess_data`**: ELO 레이팅 전이 및 고급 파생 피처(120종 이상)를 동적으로 생성합니다.
5.  **`train_model`**: `Optuna` 기반 하이퍼파라미터 튜닝이 포함된 LightGBM Ranker 모델을 학습합니다.
6.  **`evaluate_model`**: NDCG 점수 산출 및 베팅 시뮬레이션을 수행합니다.
7.  **`visualize_results_node`**: 시뮬레이션 결과를 그래프로 시각화하여 리포팅 폴더에 저장합니다.

---

## 🗄️ Data Layers & Catalog

데이터는 [catalog.yml](conf/base/catalog.yml)에 의해 관리됩니다.

- **`01_raw/`**: API 수집 원천 데이터 (CSV, **Encoding: cp949**)
- **`02_intermediate/`**: 검증을 통과한 신뢰 데이터
- **`03_primary/`**: 모든 피처가 가공된 학습용 데이터 (Parquet)
- **`06_models/`**: 학습된 모델 파일 (`.pkl`)
- **`08_reporting/`**: 시뮬레이션 결과 및 시각화 리포트

---

## ⚙️ Configuration
- **`conf/base/parameters.yml`**: 학습 대상 기간, 시계열 가중치, DB 경로, 모델 파라미터 등을 관리합니다.
- **`conf/base/catalog.yml`**: 데이터 입출력 방식 및 인코딩 설정을 관리합니다.

---

## 🧪 Testing
```powershell
uv run pytest
```

---
**Updated: 2026-04-20 (Architecture v30.0)**
