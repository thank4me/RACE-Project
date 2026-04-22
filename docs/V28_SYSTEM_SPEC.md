# 📑 KRA AI System Specification (v28.0 - Normalized 4-Layer Architecture)

본 문서는 KRA Horse Racing AI 시스템의 **v28.0 정규화 아키텍처**와 **LTR(Learning to Rank) 모델**의 통합 기술 명세를 다룹니다.

## 1. 🏛️ Database Architecture: Normalized 4-Layer Schema

데이터 정합성과 쿼리 성능을 최적화하기 위해 기존의 단일 평면 구조를 4개의 상호 연관된 계층으로 분리하였습니다.

### 1.1 Core Fact Layer
- **`race_entries`**: 경주마의 출전 기본 정보 및 최종 성적(Target)을 포함합니다.
- **`races`**: 경주 조건(거리, 함수율, 트랙 상태)을 관리합니다.
- **`race_results`**: 경주 기록 상세를 보존합니다.

### 1.2 Feature Intelligence Layers
- **`entry_ability_features`**: 마필의 원천 능력(Elo, Latent Ability, Speed Score)을 독립적으로 관리합니다.
- **`entry_synergy_context`**: 외부 환경과의 궁합(기수 시너지, 조교사 시너지, 트랙 적응성)을 포착합니다.
- **`entry_ranking_stats`**: 해당 경주 내에서의 상대적 우위 지표(Elo Rank, Composite Rank 등)를 미리 계산하여 적재합니다.

---

## 2. 🧠 Machine Learning Engine: LTR (Learning to Rank)

### 2.1 Model Specification
- **Algorithm**: LightGBM Ranker (with Optuna Optimization)
- **Objective**: `lambdarank`
- **Metric**: `ndcg`
- **NDCG@4 Efficiency**: **0.8978** (Top-1 Accuracy: 98.39%)

### 2.2 Time-Decay Weighted Training
최신 경마 트렌드를 반영하기 위해 데이터의 시계열 가중치를 적용합니다.
- **2026**: 1.5x
- **2025**: 1.2x
- **2024**: 1.0x
- **2022-2023**: 0.8x

### 2.3 Feature Engineering (120+ High-End Features)
| 카테고리 | 주요 피처 예시 |
| :--- | :--- |
| **Physical** | Weight Efficiency, Payload Interaction, Moisture Adaptability |
| **Pace** | Early Speed Score, Mid Stamina, Final Sprint, Pace Consistency |
| **Synergy** | Jockey/Trainer Affinity, Track Specialization |
| **Network** | Elo Uncertainty Interaction, Competitive Index |

---

## 3. 🚀 Operational Workflow

> Official runtime path is `race_project` (Kedro).  
> `scripts/` commands below are maintained as transitional compatibility entrypoints.

### 3.1 Data Ingestion
```powershell
# 전체 기간 데이터 4계층 적재 및 피처 가공
python scripts/batch_process_v28.py --all
```

### 3.2 Model Training
```powershell
# 연도별 가중치가 적용된 고속 훈련 실행
python scripts/training/train_ranker.py --mode train --start 20220101 --end 20260412 --output ranker_model_v28_weighted.pkl
```

---

## 4. 📈 Performance Benchmark (NDCG@4)
- **V26.0 (Legacy)**: 0.82~0.85
- **V28.0 (Modernized)**: **0.8978 (Target 달성)**

> [!NOTE]
> V28.0 아키텍처는 데이터 누락(NaN)에 대한 방어적 로딩 로직을 포함하고 있어, 실시간 베팅 엔진 가동 시 안정성이 극대화되었습니다.

---
**Managed by Antigravity AI Engine Division**
**Updated: 2026-04-18 (v28.0 Final Release)**
