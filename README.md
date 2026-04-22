# 🏇 KRA Horse Racing AI Quant Engine (v30.0 - Next-Gen Operations)

![KRA Quant Engine Banner](https://images.unsplash.com/photo-1599421141973-f1b620ce7ccd?auto=format&fit=crop&w=1200&q=80)

> **High-Performance Hybrid AI Platform for Horse Racing Quant Analysis**
>
> _Next-generation prediction engine powered by **uv-managed environment**, **Kedro Pipelines**, and **v30.0 Normalized Architecture**._

---

## ⚡ Overview (v30.0)

**KRA Horse Racing AI System**은 한국마사회 OpenAPI의 빅데이터를 분석하여 마필의 승리 확률을 정교하게 예측하고 최적의 자산 배분 전략을 제시하는 고성능 퀀트 플랫폼입니다.

v30.0 업데이트를 통해 **`uv` 패키지 관리 시스템**과 **엔터프라이즈급 `Kedro` 프레임워크**를 전면 도입하였으며, **Python 3.12.10** 기반의 안정적인 운영 환경을 구축했습니다.

---

## 🚀 Key Features

### 1. ⚡ High-Speed Environment (`uv`)
- **Fast Ingestion**: 기존 `pip` 대비 최대 10배 빠른 패키지 설치 및 동기화.
- **Deterministic Builds**: `uv.lock` 및 `pyproject.toml`을 통한 완벽한 환경 재현 보장.

### 2. 🏛️ Advanced 4-Layer Database
- **Baseline Layer**: 원천 API 데이터 무결성 보장.
- **Ability Layer**: Elo, Latent Ability 등 퀀트 지표 독립 관리.
- **Synergy Layer**: 기수/조교사/트랙 시너지 피처 최적화.
- **Ranking Layer**: 경주 내 경쟁 우위 지표 사전 적재.

### 3. 🧠 Kedro-Driven ML Pipeline
- **Modular Design**: 데이터 수집, 검증, 전처리, 학습, 평가가 독립적인 노드로 구성.
- **Auto-Feature Engineering**: ELO 레이팅 전이 및 120개 이상의 파생 피처 자동 생성.
- **Polars Integration**: 고성능 `Polars` 엔진을 통한 대용량 데이터 처리.

---

## 📂 Quick Start

### 1. Environment Setup (Recommended)
프로젝트는 성능과 안정성을 위해 `uv`를 사용합니다.

```powershell
# uv 설치 (이미 설치된 경우 생략)
# curl -LsSf https://astral.sh/uv/install.ps1 | powershell -Command "-"

# 가상환경 구축 및 의존성 동기화
uv python install 3.12.10
uv sync
```

### 2. Operational Workflow
모든 데이터 운영은 `race_project` 내의 Kedro 파이프라인을 통해 수행됩니다.

```powershell
cd race_project

# 최신 경주 데이터 수집 및 모델 재학습 (파라미터 지정)
uv run --python 3.12.10 kedro run --params "start_date=20260418,end_date=20260419"

# 현재 데이터 기반 지식 그래프 생성/업데이트
uv run graphify --update
```

---

## 🛠️ Tech Stack
- **Core**: Python 3.12.10
- **Package Manager**: [uv](https://github.com/astral.sh/uv)
- **Orchestration**: [Kedro](https://kedro.org/)
- **Data Engine**: Pandas, Polars, PyArrow
- **ML Engine**: LightGBM (Ranker), Scikit-learn, Optuna
- **Database**: SQLite3 (v22.10 Normalized Schema)

---

## 📜 Documentation & Reports
- [📑 System Specification (v30.0)](./docs/V28_SYSTEM_SPEC.md) - 핵심 기술 명세서
- [📊 Knowledge Graph Report](./graphify-out/GRAPH_REPORT.md) - 코드/데이터 지식 그래프 분석
- [🚩 Operational Guide](./docs/OPERATIONAL_GUIDE.md) - 운영 및 워크플로우 가이드

---

**Developed & Managed by Antigravity AI Engine Division**  
**Updated: 2026-04-20 (v30.0 Next-Gen Release)**
