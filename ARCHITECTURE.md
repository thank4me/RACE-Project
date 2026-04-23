# RACE 시스템 아키텍처

4계층 하이브리드 아키텍처: Go + Rust + Python + Kedro

## 개요

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           데이터 흐름 (Data Flow)                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌─────────┐ │
│  │  Go 수집기   │────▶│ Rust 전처리  │────▶│ Kedro 파이프 │────▶│ Python  │ │
│  │  (Collector) │     │ (Preprocessor)    │ │ line       │     │ (Train) │ │
│  └──────────────┘     └──────────────┘     └──────────────┘     └────┬────┘ │
│         │                                                              │      │
│         │                                                              ▼      │
│         │                                                       ┌─────────┐  │
│         │                                                       │  ONNX   │  │
│         │                                                       │ Export  │  │
│         │                                                       └────┬────┘  │
│         │                                                            │       │
│         ▼                                                            ▼       │
│  ┌──────────────┐                                           ┌──────────────┐│
│  │  data/01_raw/ │                                           │  Go 서빙     ││
│  │  Parquet     │                                           │  (Serving)   ││
│  │              │                                           │   :3002      ││
│  └──────────────┘                                           └──────┬───────┘│
│                                                                    │        │
│                                                                    ▼        │
│                                                            ┌──────────────┐ │
│                                                            │ Rust ONNX    │ │
│                                                            │ :3001 (업스트림)│
│                                                            └──────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 레이어 역할

| 레이어 | 언어 | 책임 | 인터페이스 |
|--------|------|------|------------|
| **수집** | Go | KRA API 병렬 호출, Parquet 저장 | `data/01_raw/race_{date}_{meet}.parquet` |
| **전처리** | Rust | Elo 계산, 피처 엔지니어링 (31개 피처) | Kedro MemoryDataSet |
| **오케스트레이션** | Kedro (Python) | 데이터 계보, 의존성 관리, 실행 트래킹 | Catalog 인터페이스 |
| **학습** | Python | LightGBM 학습, 하이퍼파라미터 튜닝, ONNX보내기 | `.onnx` 파일 |
| **서빙** | Go → Rust | HTTP API, 실시간 예측 (Go 프록시 → Rust ONNX) | REST `:3002` → `:3001` |

---

## 디렉토리 구조

```
RACE/
├── collector/              # Go 수집 레이어
│   └── main.go            # KRA API → Parquet
├── serving/               # Go 서빙 레이어
│   └── main.go           # HTTP API :3002 → Rust 프록시
├── pkg/
│   ├── api/              # KRA API 클라이언트 (Go)
│   └── parquet/          # Parquet 작성기 (Go + Arrow)
├── race_project/
│   ├── rust_worker/      # Rust 전처리 + ONNX
│   │   ├── src/lib.rs   # RaceFeatureExtractor, ONNXModel
│   │   └── src/bin/server.rs  # Axum HTTP :3001
│   └── src/race_project/ # Kedro 파이프라인
│       ├── pipeline.py  # 노드 정의
│       ├── nodes/preprocess_split.py  # Rust 통합
│       └── data/fetch.py  # Parquet 읽기
├── core/                  # Python 레거시 (점진적 정리 중)
├── data/01_raw/          # Go 수집기 출력
└── archive/core_legacy/  # 정리된 레거시 파일
```

---

## 인터페이스 명세

### 1. 수집 → 전처리 (Parquet)

**파일 형식:** `data/01_raw/race_YYYYMMDD_{meet}.parquet`

| 컬럼 | 타입 | 설명 |
|------|------|------|
| `meet` | string | 경마장 코드 ("1", "2", "3") |
| `rc_date` | string | 경주일 (YYYYMMDD) |
| `rc_no` | int32 | 경주 번호 |
| `hr_no` | string | 마번 |
| `hr_name` | string | 마명 |
| `ord` | int32 | 순위 |
| `wg_hr` | int32 | 마체중 |
| `jockey` | string | 기수 |
| `trainer` | string | 조교사 |
| `rc_time` | float64 | 기록 |
| `track` | string | 경주장 상태 |
| `weather` | string | 날씨 |
| `distance` | int32 | 거리 |
| `odds` | float64 | 배당률 |
| `rating` | float64 | ELO 레이팅 |

### 2. 전처리 → 학습 (Kedro)

**Rust 노드:** `preprocess_and_split_node`

```python
# 입력: validated_data (pd.DataFrame)
# 출력: train_dataset, validation_dataset (tuple)

import rust_worker
extractor = rust_worker.RaceFeatureExtractor()
processed_list = extractor.process_batch(race_dicts)  # 31개 피처 생성
```

**생성 피처 (31개):**
- `race_strength_index`, `competition_intensity`
- `elo_rank`, `weight_rank`, `speed_rank`
- `synergy_effect_score`, `jk_synergy`, `tr_synergy`
- `early_speed_score`, `mid_stamina_score`, `final_sprint_score`
- `pace_consistency`, `performance_acceleration`
- `competitiveness_index`, `physical_score`
- `track_affinity`, `distance_specialization`
- `rest_recovery_effect`, `condition_adaptability`
- `elo_uncertainty_interaction`, `payload_weight_interaction`
- `pace_congestion_index`, `composite_rank`

### 3. 학습 → 서빙 (ONNX)

**모델 경로:** `race_project/data/06_models/trained_model_v82.onnx`

**입력:** `[batch_size, 31]` (float32)
**출력:** `[batch_size]` (float32 - 예측 확률)

### 4. 서빙 API

#### Go 서버 (`:3002`) - 프록시

```http
POST /predict
Content-Type: application/json

{
  "features": [0.5, 0.3, ..., 0.8],  // 31 * batch_size elements
  "batch_size": 1
}

Response:
{
  "scores": [0.85],
  "backend": "go_proxy"
}
```

```http
GET /health

Response:
{
  "status": "online",
  "model_loaded": true
}
```

#### Rust 서버 (`:3001`) - 업스트림

동일 인터페이스, `backend: "rust_onnx"`

---

## 실행 명령

```powershell
# 1. 데이터 수집 (Go)
go run ./collector -date 20240101 -meet 1

# 2. 파이프라인 실행 (Kedro)
cd race_project
uv run kedro run

# 3. Rust 서버 실행 (ONNX)
cd race_project/rust_worker
cargo run --release --bin server -- models/model.onnx

# 4. Go 서버 실행 (프록시)
cd serving
$env:UPSTREAM_URL="http://localhost:3001"
./server.exe

# 5. 테스트
curl -X POST http://localhost:3002/predict \
  -H "Content-Type: application/json" \
  -d '{"features": [0.5, 0.3, ...], "batch_size": 1}'
```

---

## 마이그레이션 상태 (2026-04-24)

| 단계 | 상태 | 비고 |
|------|------|------|
| Phase 1.1: Go 수집기 Parquet | ✅ 완료 | `collector/main.go` |
| Phase 1.2: Rust-Kedro 통합 | ✅ 완료 | `preprocess_and_split_node` |
| Phase 1.3: 레거시 정리 | ✅ 완료 | 6개 파일 archived |
| Phase 2.1: Go 서빙 | ✅ 완료 | `serving/main.go` (프록시) |
| Phase 2.2: 점진적 전환 | ⚠️ 대기 | 부하테스트 필요 |
| Phase 3.2: 문서화 | ✅ 완료 | 본 문서 |

---

## 성능 지표

| 구분 | v8.2 현재값 | 목표 |
|------|------------|------|
| NDCG@4 | 0.687 | 유지 |
| 추론 속도 | 0.7ms/건 (Rust) | Go < 1ms (±10% 허용) |
| Hit@1 | 31.2% | 유지 |
| Hit@2 | 48.7% | 유지 |
| Hit@3 | 62.1% | 유지 |

---

## 주의사항

1. **Windows ONNX:** `onnxruntime_go`가 Windows에서 빌드 제약 발생 → Go 서버를 프록시 패턴으로 구현
2. **Python path:** `race_project` 내에서 `kedro run` 실행 필요
3. **Rust 전처리:** `rust_worker` 빌드 후 PyO3 바인딩 자동 생성
