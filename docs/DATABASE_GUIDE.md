# KRA QUAD Database Guide (v28 Hybrid)

본 문서는 v28 기준으로 데이터 무결성, 안정성, 처리 속도를 동시에 달성하기 위한
`Python + Rust + Kedro + SQLite` 하이브리드 운영 원칙을 정리합니다.

## 1. Canonical Storage Decision

- **Primary database**: `db/KRA_QUAD.db` (SQLite)
- **Canonical source of truth**: SQLite 4-Layer 스키마
- **Pipeline orchestrator**: `race_project` (Kedro)
- **Performance/Integrity assist**: Rust 검증 루틴 + Python/Polars 전처리

## 2. v28 4-Layer Schema

### 2.1 Core Fact Layer
- `races`: 경주 메타(거리, 함수율, 트랙 상태)
- `race_entries`: 출전 엔트리 및 타깃(`ord`) 포함
- `race_results`: 결과 상세 및 보정 기록(`standardized_time`)

### 2.2 Feature Intelligence Layer
- `entry_ability_features`: 능력 기반 피처(Elo, latent, pace core)
- `entry_synergy_context`: 기수/조교사/환경 궁합 피처
- `entry_ranking_stats`: 경주 내 상대 우위 랭킹 피처

## 3. Data Integrity Gate Design

운영 파이프라인은 아래 게이트를 순차 통과해야 합니다.

1. **Raw fetch gate**: API 응답 파싱/인코딩 복구(`cp949`, `utf-8`)
2. **Validation gate**: 필수 컬럼/타입/비정상값 검사
3. **Rust integrity gate**: 행 단위 동기화/무결성 체크(활성 시)
4. **DB write gate**: 키 충돌 및 배치 저장 결과 검증
5. **Feature completeness gate**: 4-Layer 피처 누락률 확인

## 4. Official Runtime Path

- 공식 운영 경로: `race_project`
  - `race_project/src/race_project/pipeline.py`
  - `race_project/src/race_project/nodes.py`
  - `race_project/conf/base/catalog.yml`
- `scripts/` 경로는 과도기 호환용으로 유지하며 점진 이관합니다.

## 5. Decision Matrix (v28)

| Data shape | Primary choice | In-project usage |
| :--- | :--- | :--- |
| Relational and query-heavy | SQLite | race/ranking/feature persistence |
| Pipeline intermediate | Kedro Catalog (Parquet) | validated/preprocessed datasets |
| Model artifacts | Pickle/Joblib | `models/*.pkl` |
| Human-readable configs | JSON/YAML | track params, pipeline params |

## 6. Performance and Stability Notes

- 배치 저장은 다건 처리로 수행하고 실패 시 재시도/로그를 남깁니다.
- 학습 단계 진입 전 누락값/컬럼 결손에 대한 방어 로딩을 수행합니다.
- 학습/리포트 환경의 라이브러리 버전 정합성(특히 sklearn)을 유지합니다.
- 평가 기준(`NDCG@4`, `Top-1`)은 모델 업데이트 게이트로 사용합니다.

## 7. Operational Checklist

- DB 초기화: `scripts/init_db.py` 또는 Kedro 초기화 절차
- 수집: 공식적으로 Kedro 파이프라인에서 실행
- 적재 확인: `races`, `race_entries`, `race_results` 건수 검증
- 피처 확인: 3개 feature table 누락률 검증
- 모델 산출물 확인: `models/` 생성 및 리포트 검토

## 8. 2026-04 Hardening Notes (Integrity + Config)

### 8.1 Config-driven split points (no hardcoded dates)
- Split points are configured in:
  - `race_project/conf/base/parameters.yml` → `model_params.{train_end_date,val_end_date,test_start_date}`
- Training/Evaluation nodes consume `params:model_params` and apply defensive fallbacks when splits produce empty windows.

### 8.2 Raw dataset encoding
- `race_project/conf/base/catalog.yml` uses `utf-8` for `raw_race_results` (`data/01_raw/race_results.csv`).
  - This avoids `cp949` decode errors when the CSV contains UTF-8 bytes.

### 8.3 Canonical DB path injection
- Kedro nodes receive `params:database_path` and resolve it from repo root to ensure the pipeline writes to:
  - `db/KRA_QUAD.db`

### 8.4 DB normalization & recovery (production DB)
Applied in the production DB to restore relational integrity:
- Track code normalization: remove numeric codes (`'1','2','3'`) in favor of canonical Korean names.
- Quarantine of suspicious results:
  - `race_results_quarantine` created and used to isolate rows where `race_entries.ord=99` conflicts with `race_results` (2025 window).
- Header backfill for missing race headers:
  - `race_header_backfill_candidates` created from entries missing headers
  - placeholder headers inserted into `races` with `extra_json.source=header_backfill_candidates`

### 8.5 API runtime options (reduce hardcoding)
`core/api_client.py` reads API runtime options from `configs/global_config.json` (`api_settings`) or env overrides:
- `timeout_sec`, `max_pages`
- `rows_fetch_all`, `rows_default`, `rows_stats`, `rows_single`

## 9. Integrity / Recovery Scripts (runbooks)

### 9.1 Quick integrity checks
- `race_project/scripts/check_data_integrity.py`
  - Validates Kedro artifacts exist and prints row counts/date ranges
  - Prints DB table list and row counts
- `race_project/scripts/verify_db_integrity.py`
  - Strong relational checks (duplicate keys, join coverage, ord sanity)
  - Supports `--db`, `--scoped-start`, `--scoped-end`
- `race_project/scripts/verify_yearly_integrity.py`
  - Yearly integrity snapshot for 2022–2025

### 9.2 Recovery utilities (production DB)
- `race_project/scripts/prepare_db_recovery_plan.py`
  - Generates `race_project/scripts/recovery_plan.sql`
- `race_project/scripts/apply_track_normalization.py`
  - Safe track_code normalization (handles UNIQUE collisions)
- `race_project/scripts/apply_recovery_stage2.py`
  - Quarantine `ord=99` conflicts + build `race_header_backfill_candidates`
- `race_project/scripts/apply_header_backfill.py`
  - Inserts placeholder headers into `races` from candidates (`--execute` to apply)

### 9.3 Optional: refresh placeholder headers from API (quota-limited)
- `race_project/scripts/refresh_backfilled_headers_from_api.py`
  - Updates placeholder headers in `races` using KRA API results
  - Supports `--execute` and `--limit`
- `race_project/scripts/check_header_refresh_status.py`
  - Shows progress: remaining placeholder headers vs refreshed headers

### 9.4 Ghost Races / Missing Results 복구 (2026-04 신규)

**`race_project/scripts/recover_ghost_races_from_api_214.py` (v4.0 Dual API)**

과거 '유령 경기' 및 성적 누락분을 API214_1과 API4_3을 조합하여 복구하는 통합 스크립트.

| 옵션 | 설명 |
| :--- | :--- |
| `--mode ghost` | `extra_json` 태그 기반 유령 경기만 복구 |
| `--mode incomplete` | 함수율/마체중 누락 및 미완성 성적 보완 (v4.5) |
| `--cleanup` | 유효 성적 0건인 유품 경주(Ghost) 삭제 옵션 |
| `--api 4_3` | API4_3 사용 (성적+함수율+마체중 통합 보완) |
| `--api auto` | 214 먼저 시도 후 4_3 fallback |
| `--order ASC/DESC` | 복구 방향 (최신 우선: DESC, 과거 우선: ASC) |
| `--start-date YYYYMMDD` | 특정 날짜 이후만 복구 |

```powershell
# [v4.5] 권장 통합 보완 및 정제 명령어
python race_project/scripts/recover_ghost_races_from_api_214.py --mode incomplete --api 4_3 --execute --limit 3000
python race_project/scripts/recover_ghost_races_from_api_214.py --mode all-missing --cleanup --api 4_3 --execute --limit 2000
```

### 9.5 Recommended recovery sequence (operational runbook)

Before any write operation, take a file-level backup of the SQLite DB:
- Backup example:
  - `copy c:\Work\RACE\db\KRA_QUAD.db c:\Work\RACE\db\KRA_QUAD_backup_<timestamp>.db`

Recommended execution order:
1) Generate a plan (read-only)
   - Run: `python race_project/scripts/prepare_db_recovery_plan.py`
   - Output: `race_project/scripts/recovery_plan.sql`
2) Normalize track_code safely (write)
   - Run: `python race_project/scripts/apply_track_normalization.py`
3) Quarantine suspicious results (write)
   - Run: `python race_project/scripts/apply_recovery_stage2.py`
   - Outputs: `race_results_quarantine`, `race_header_backfill_candidates`
4) Backfill missing headers (write)
   - Dry-run: `python race_project/scripts/apply_header_backfill.py`
   - Execute: `python race_project/scripts/apply_header_backfill.py --execute`
5) Verify integrity (read-only)
   - Run: `python race_project/scripts/verify_db_integrity.py`
   - Run: `python race_project/scripts/verify_yearly_integrity.py`

Optional post-step:
- Refresh placeholder headers from API (quota-limited):
  - `python race_project/scripts/refresh_backfilled_headers_from_api.py --execute --limit 100`
  - Use `python race_project/scripts/check_header_refresh_status.py` to track progress.



## 10. 2026-04-19 데이터 복구 성과 기록

### 10.1 Ghost Races 복구 결과
- **복구 전**: Ghost Candidates 3,305건 (헤더+성적 모두 없음)
- **복구 후**: **2,757건 성공** (성공률 83%) / 나머지 548건은 실제 취소 경주(Phantom)
- **도구**: 
ecover_ghost_races_from_api_214.py + API214_1

### 10.2 성적 누락분 복구 결과
- **복구 전**: 성적 누락 경주 7,269건
- **복구 후**: **완전한 데이터 4,737건 → 8,780건** (86.4%)
- **총 성적 레코드**: ~10,000건 → **92,522건**
- **도구**: API4_3 (캐시 활용, 고속) + API214_1 (헤더 동시 복구)

### 10.3 현재 DB 상태 (2026-04-19 기준)
| 연도 | 완전 경주 수 | 잔여 누락 |
| :--- | :---: | :---: |
| 2022년 | 2,237건 | 138건 (API 미제공) |
| 2023년 | 2,222건 | 269건 |
| 2024년 | 2,157건 | 313건 |
| 2025년 | 2,041건 | 605건 |
| 2026년 | 123건 | - |

### 10.4 최종 데이터 무결성 상태 (2026-04-20 기준)
- **함수율(Moisture)**: **누락 0건 (100% 확보)** - API4_3 캐시 텍스트 파싱을 통해 전수 보완.
- **마체중(Weight)**: **누락 0건 (100% 확보)** - `wgHr` 필드 파싱 및 정제 완료.
- **유령 경주(Ghost Races)**: 1,423건 정제 완료 (유효 성적 0건 기준).
- **성적 데이터**: 잔여 누락 269건 (legitimate scratches/DNF).

---

**Managed by Antigravity AI Engine Division**  
**Updated**: 2026-04-20 (v22.14 - Integrated Supplementation, Cleanup)