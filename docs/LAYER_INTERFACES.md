# 레이어 인터페이스 명세

## 1. 수집 레이어 (Go)

### collector/main.go

**사용법:**
```powershell
go run ./collector -key $env:KRA_SERVICE_KEY -date 20240101 -meet 1 -output data/01_raw
```

**플래그:**
| 플래그 | 기본값 | 설명 |
|--------|--------|------|
| `-key` | `KRA_SERVICE_KEY` 환경변수 | KRA API 키 |
| `-meet` | "1" | 경마장 (1:서울, 2:부산경남, 3:제주) |
| `-date` | 오늘 | 수집일 (YYYYMMDD) |
| `-api` | "4_3" | API 버전 (4_3, 26_2, 214) |
| `-output` | "data/01_raw" | Parquet 출력 경로 |

**출력 파일:**
```
data/01_raw/
├── race_20240101_1.parquet
├── race_20240101_2.parquet
└── race_20240101_3.parquet
```

---

## 2. 전처리 레이어 (Rust)

### rust_worker::RaceFeatureExtractor

**Python 바인딩:**
```python
import rust_worker

extractor = rust_worker.RaceFeatureExtractor()
result = extractor.process_batch(race_dicts)  # List[Dict] -> List[Dict]
```

**입력 필드:**
```python
{
    "rcDate": str,      # "20240101"
    "meet": str,        # "1", "2", "3"
    "rcNo": int,
    "hrNo": str,
    "hr_name": str,
    "wgHr": float,
    "wgBudam": float,
    "ord": int,
    "rcDist": int,
    "jkNo": str,
    "trNo": str,
    "elo_rating": float,
}
```

**출력 피처 (31개):**

| 피처명 | 설명 | 범위 |
|--------|------|------|
| `race_strength_index` | 경주 강도 지수 | [0, 1] |
| `competition_intensity` | 경쟁 강도 | [0, 1] |
| `elo_rank` | ELO 순위 비율 | [0, 1] |
| `weight_rank` | 마체중 순위 | [0, 1] |
| `speed_rank` | 속도 순위 | [0, 1] |
| `synergy_rank` | 시너지 순위 | [0, 1] |
| `composite_rank` | 종합 순위 | [0, 1] |
| `early_speed_score` | 초반 속도 | [0, 1] |
| `mid_stamina_score` | 중반 지구력 | [0, 1] |
| `final_sprint_score` | 최종 스퍼트 | [0, 1] |
| `pace_consistency` | 페이스 일관성 | [0, 1] |
| `performance_acceleration` | 가속력 | [0, 1] |
| `competitiveness_index` | 경쟁력 지수 | [0, 1] |
| `physical_score` | 체력 점수 | [0, 1] |
| `track_affinity` | 경기장 적응 | [0, 1] |
| `distance_specialization` | 거리 특화 | [0, 1] |
| `rest_recovery_effect` | 휠გ恢复 효과 | [0, 1] |
| `condition_adaptability` | 상태 적응 | [0, 1] |
| `synergy_effect_score` | 시너지 효과 | [0, 1] |
| `jk_synergy` | 기수 시너지 | float |
| `tr_synergy` | 조교사 시너지 | float |
| `elo_uncertainty_interaction` | ELO-불확실성 상호작용 | float |
| `payload_weight_interaction` | 부담중량-체중 상호작용 | float |
| `pace_congestion_index` | 페이스 혼잡 지수 | [0, 1] |
| `rust_optimized_feature_1` | 최적화 피처 1 | float |
| `rust_optimized_feature_2` | 최적화 피처 2 | float |
| `updated_elo` | 업데이트된 ELO | float |
| `latent_ability` | 잠재력 | float |
| `uncertainty` | 불확실성 | float |
| `season_weight` | 계절 가중치 | float |
| `monthly_intensity` | 월별 강도 | float |

---

## 3. 오케스트레이션 레이어 (Kedro)

### 파이프라인 노드 순서

```
fetch_race_data_range (Go Parquet 읽기)
    ↓
merge_raw_results
    ↓
validate_ingestion_node (Rust 검증)
    ↓
ingest_to_db
    ↓
preprocess_and_split_node (Rust 전처리) ← 31개 피처 생성
    ↓
train_model (LightGBM)
    ↓
evaluate_model
    ↓
visualize_results
```

### Catalog 설정 (conf/base/catalog.yml)

```yaml
raw_race_results:
  type: PartitionedDataset
  dataset: pandas.ParquetDataset
  path: data/01_raw
  filename_suffix: .parquet

train_dataset:
  type: pandas.ParquetDataset
  filepath: data/04_feature/train.parquet

validation_dataset:
  type: pandas.ParquetDataset
  filepath: data/04_feature/validation.parquet

trained_model:
  type: pickle.PickleDataset
  filepath: data/06_models/trained_model_v82.pkl
```

---

## 4. 학습 레이어 (Python)

### LightGBM 파라미터

```python
model_params = {
    "objective": "lambdarank",
    "metric": "ndcg",
    "eval_at": [1, 3, 5],
    "n_estimators": 100,
    "learning_rate": 0.05,
    "num_leaves": 31,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
}
```

### ONNX Export

```python
import lightgbm as lgb
import skl2onnx

model = lgb.LGBMRanker(**model_params)
model.fit(X_train, y_train, group=group_train)

# ONNX 변환
onnx_model = skl2onnx.convert_lightgbm(
    model,
    initial_types=[('input', FloatTensorType([None, 31]))]
)
with open("model.onnx", "wb") as f:
    f.write(onnx_model.SerializeToString())
```

---

## 5. 서빙 레이어 (Go + Rust)

### Go 서버 (3002) - 프록시

**환경변수:**
| 변수 | 기본값 | 설명 |
|------|--------|------|
| `PORT` | "3002" | 서버 포트 |
| `UPSTREAM_URL` | "http://localhost:3001" | Rust 서버 주소 |
| `ONNX_MODEL_PATH` | "race_project/data/06_models/trained_model_v82.onnx" | 모델 경로 |

**동작:**
1. `/predict` 요청 수신
2. Rust 서버(3001)로 프록시
3. Rust 응답에서 `backend`를 `go_proxy`로 변경
4. 응답 반환
5. Rust 서버 실패시 fallback 응답 반환

### Rust 서버 (3001) - ONNX 추론

**사용법:**
```powershell
cargo run --release --bin server -- models/model.onnx
```

**API:**
```http
POST /predict
Content-Type: application/json

{
  "features": [f32; 31 * batch_size],
  "batch_size": 1
}

Response:
{
  "scores": [f32; batch_size],
  "backend": "rust_onnx"
}
```

---

## 에러 코드

| 코드 | 설명 | 발생 위치 |
|------|------|----------|
| `PARQUET_NOT_FOUND` | Parquet 파일 없음 | Go collector |
| `RUST_WORKER_MISSING` | rust_worker 미빌드 | Kedro |
| `ONNX_LOAD_FAILED` | ONNX 모델 로드 실패 | Rust/Go server |
| `UPSTREAM_UNAVAILABLE` | Rust 서버 연결 실패 | Go server |
| `INFERENCE_ERROR` | 추론 실패 | Rust server |
