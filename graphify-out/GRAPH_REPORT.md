# Graph Report - .  (2026-04-20)

## Corpus Check
- 148 files · ~109,776 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 779 nodes · 1338 edges · 60 communities detected
- Extraction: 64% EXTRACTED · 36% INFERRED · 0% AMBIGUOUS · INFERRED: 481 edges (avg confidence: 0.6)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Core Utilities & Helpers|Core Utilities & Helpers]]
- [[_COMMUNITY_Data Structure & Logic|Data Structure & Logic]]
- [[_COMMUNITY_System Core|System Core]]
- [[_COMMUNITY_Database Interface|Database Interface]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 5|Community 5]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Monitoring & Logging|Monitoring & Logging]]
- [[_COMMUNITY_Configuration Management|Configuration Management]]
- [[_COMMUNITY_Cache & Persistence|Cache & Persistence]]
- [[_COMMUNITY_Strategy Orchestrator|Strategy Orchestrator]]
- [[_COMMUNITY_Data Preprocessing (Polars)|Data Preprocessing (Polars)]]
- [[_COMMUNITY_Kedro Data Pipeline|Kedro Data Pipeline]]
- [[_COMMUNITY_API Client & Normalization|API Client & Normalization]]
- [[_COMMUNITY_Database Integrity Checks|Database Integrity Checks]]
- [[_COMMUNITY_Database Recovery Logic|Database Recovery Logic]]
- [[_COMMUNITY_Query Filtering Tests|Query Filtering Tests]]
- [[_COMMUNITY_Community 18|Community 18]]
- [[_COMMUNITY_Rust Worker Integration|Rust Worker Integration]]
- [[_COMMUNITY_Yearly Integrity Validation|Yearly Integrity Validation]]
- [[_COMMUNITY_Community 21|Community 21]]
- [[_COMMUNITY_Kedro Test Infrastructure|Kedro Test Infrastructure]]
- [[_COMMUNITY_Community 23|Community 23]]
- [[_COMMUNITY_System Bootstrapper|System Bootstrapper]]
- [[_COMMUNITY_Header Backfill Logic|Header Backfill Logic]]
- [[_COMMUNITY_Community 26|Community 26]]
- [[_COMMUNITY_Database Initialization|Database Initialization]]
- [[_COMMUNITY_Community 28|Community 28]]
- [[_COMMUNITY_Community 29|Community 29]]
- [[_COMMUNITY_API Status Monitor|API Status Monitor]]
- [[_COMMUNITY_Race Data Cleanup|Race Data Cleanup]]
- [[_COMMUNITY_Global Project Settings|Global Project Settings]]
- [[_COMMUNITY_API Integration Testing|API Integration Testing]]
- [[_COMMUNITY_Community 34|Community 34]]
- [[_COMMUNITY_Community 35|Community 35]]
- [[_COMMUNITY_Community 36|Community 36]]
- [[_COMMUNITY_Community 37|Community 37]]
- [[_COMMUNITY_Security & Hot-Reload|Security & Hot-Reload]]
- [[_COMMUNITY_Community 39|Community 39]]
- [[_COMMUNITY_Community 40|Community 40]]
- [[_COMMUNITY_Community 41|Community 41]]
- [[_COMMUNITY_Community 42|Community 42]]
- [[_COMMUNITY_Model Training Interface|Model Training Interface]]
- [[_COMMUNITY_Community 44|Community 44]]
- [[_COMMUNITY_Community 45|Community 45]]
- [[_COMMUNITY_Community 46|Community 46]]
- [[_COMMUNITY_Community 47|Community 47]]
- [[_COMMUNITY_Community 48|Community 48]]
- [[_COMMUNITY_Community 49|Community 49]]
- [[_COMMUNITY_Community 50|Community 50]]
- [[_COMMUNITY_Community 51|Community 51]]
- [[_COMMUNITY_Community 52|Community 52]]
- [[_COMMUNITY_Community 53|Community 53]]
- [[_COMMUNITY_Community 54|Community 54]]
- [[_COMMUNITY_Community 55|Community 55]]
- [[_COMMUNITY_Community 56|Community 56]]
- [[_COMMUNITY_Community 57|Community 57]]
- [[_COMMUNITY_Community 58|Community 58]]
- [[_COMMUNITY_Community 59|Community 59]]

## God Nodes (most connected - your core abstractions)
1. `KRA_DB_Helper` - 60 edges
2. `KRA_API_Client` - 44 edges
3. `RaceDataHelper` - 37 edges
4. `StatsHelper` - 37 edges
5. `MasterDataHelper` - 33 edges
6. `PredictionHelper` - 32 edges
7. `KRA_API_Client` - 30 edges
8. `CacheManager` - 26 edges
9. `FactorResult` - 25 edges
10. `KRAFeatureExtractor` - 24 edges

## Surprising Connections (you probably didn't know these)
- `repair_missing_weather.py ───────────────────────── weather / track_state 가 비어있는` --uses--> `KRA_API_Client`  [INFERRED]
  race_project\scripts\repair_missing_weather.py → core\api_client.py
- `get_db()` --calls--> `KRA_DB_Helper`  [INFERRED]
  core\api_server.py → core\db_helper.py
- `[v19.0] 경기장별 특화 설정을 컨텍스트 범위 내에서 로드합니다.     사용법:         with config.track_contex` --uses--> `ConfigLoader`  [INFERRED]
  core\config.py → core\config_loader.py
- `[v19.0] 레거시 로직 제거됨. ConfigLoader 캐시 초기화만 수행.` --uses--> `ConfigLoader`  [INFERRED]
  core\config.py → core\config_loader.py
- `parse()` --calls--> `load()`  [INFERRED]
  core\config\parsers.py → core\config_loader.py

## Communities

### Community 0 - "Core Utilities & Helpers"
Cohesion: 0.03
Nodes (54): _preprocess_race_data(), KRA_DB_Helper: 통합 데이터베이스 헬퍼 (리팩토링 버전) 개별 헬퍼 클래스를 조합하여 사용, [v22.10] 경주 결과 정보 대량 저장., [v22.10] 경주 결과 정보 저장., [v22.10] 백테스트용 출전 정보 조회., [v22.10] 경주 데이터 존재 여부 확인., [v22.10] 매니페스트 상태 조회., [v22.10] 매니페스트 상태 업데이트. (+46 more)

### Community 1 - "Data Structure & Logic"
Cohesion: 0.05
Nodes (55): KRA_API_Client, KRA_API_Interface.py (V2.0 - Refactored Open API Hub) 공공데이터포털(data.go.kr) KRA 마사, [v20.4] KRA API의 계층 구조를 안전하게 리스트로 평탄화합니다.         데이터가 사전이 아니거나 예상된 구조(body.item, [v20.3] 안전한 HTTP GET 요청 및 데이터 정규화., 모든 페이지의 데이터를 순차적으로 수집합니다 (Atomic)., [v20.3] 캐싱 로직이 통합된 경주 결과 조회., [v22.9] 출전표 상세정보 수집 (API26_2/entrySheet_2)., [v22.12] API214_1(경주성적정보)를 사용하여 과거 경주(Ghost Races)의 헤더와 성적을 복구합니다.         가이드에 (+47 more)

### Community 2 - "System Core"
Cohesion: 0.04
Nodes (31): BaseFeatureExtractor, Base Feature Extractor: 기본 특징 추출 모듈, [v27.0] 추출된 피처들을 모델 학습에 적합한 범위로 스케일링합니다.         현재는 런타임 안정성을 위해 원본 피처를 그대로 반환합니, # TODO: 로컬 통계 기반 Min-Max Scaling 또는 z-score 정규화 로직 추가 예정, CloserAnalysisExtractor, Closer Analysis Extractor: 클로저 분석 모듈, 클로저 잠재력 분석: 후반 추입 가능성 산출, [Phase 3] 마필 및 경주 환경의 특성을 정렬 분석하여     머신러닝 모델을 위한 파생 변수(Features)를 추출하는 지능화 모듈. (+23 more)

### Community 3 - "Database Interface"
Cohesion: 0.06
Nodes (52): _apply_column_cleaning(), clean_api_results(), KRADataProcessor, KRA_DB_Helper, EloPacer, 체스/E-스포츠의 Elo 레이팅 개념을 경마(다인전)에 맞게 확장한 엔진입니다.     출전한 마필들끼리 1:1 매치업 상태를 시뮬레이션하여, 해당 경주에 출전한 마필들의 평균 레이팅 산출.         대상 경주처럼 평균이 1800인 경주와 하위군 1300인 경주의 Z-Score를, EloPacer 초기화          Args:             k_factor: 레이팅 변동 민감도 (기본값: 32.0) (+44 more)

### Community 4 - "Community 4"
Cohesion: 0.05
Nodes (30): 단일 마필 업데이트 (기존 호환성 유지), [Mojo-Ready] 대량의 마필 상태를 한 번에 업데이트합니다.         Mojo의 SIMD/Parallelize 구문으로 이식하기 최, KRAQuantOptimizerCore, 탐색된 파라미터를 엔진 런타임 설정에 실시간 주입, [v22.0] 통합 분석 엔진 최적화 코어     모든 트랙(S/B/J)의 물리, 전략, 가중치 파라미터를 통합 관리하고 최적화합니다., 교차 검증을 통한 가중 평균 스코어 산출, 최적화된 결과를 해당 트랙의 JSON 파일에 영구 저장, 최신 v21.x 엔진 사양에 맞춘 전체 탐색 공간 정의 (+22 more)

### Community 5 - "Community 5"
Cohesion: 0.06
Nodes (29): _assemble_results(), get_db(), get_kalman_filter(), get_kelly_optimizer(), get_model(), get_normalizer(), load_model(), predict_race() (+21 more)

### Community 6 - "Community 6"
Cohesion: 0.11
Nodes (28): ABC, KRAQuantEngine, 가중치를 적용하여 점수를 통합합니다.          Args:             results: 전략 실행 결과 리스트, [v20.3] Strategy-Based Quant Engine.     Acts as a Strategy Executor for modular, 마필 순위를 최종화하고 시나리오 및 RI 정보를 생성합니다.          Args:             scored_horses: 점수가, 퀀트 엔진 초기화          Args:             track_config: 트랙별 설정 (Optional), 로지스틱 매핑을 사용하여 점수를 확률로 변환합니다.          Args:             score: 변환할 점수, 신뢰도 지수(RI)를 계산합니다.          Args:             top_4: 상위 4위 마필 리스트             tr (+20 more)

### Community 7 - "Community 7"
Cohesion: 0.06
Nodes (31): ConfigCacheManager, Clear all expired cache files.          Returns:             int: Number of expi, 캐시에서 설정 가져오기 (TTL 검사 포함), 오래된 캐시 항목 정리 (LRU 방식), 설정 파일 경로 검증 및 sanitization, _load_global_settings(), _check_module_loaded(), load() (+23 more)

### Community 8 - "Monitoring & Logging"
Cohesion: 0.07
Nodes (26): Monitor, Monitor: 모니터링 및 로깅 모듈, 분석 리포트를 이메일 첨부파일로 전송합니다., build_horse_data(), get_recommendation(), print_progress(), process_race(), Orchestrator Pipeline Module 파이프라인 실행 로직 분리 (+18 more)

### Community 9 - "Configuration Management"
Cohesion: 0.08
Nodes (21): EnvLoader, load_from_env(), Env Loader: 환경 변수 로더 모듈, _validate(), _validate_dict(), _validate_list(), _validate_numeric(), deep_merge() (+13 more)

### Community 10 - "Cache & Persistence"
Cohesion: 0.12
Nodes (7): Cache Manager: 캐시 관리 모듈, _get_connection(), MigrationHelper, Migration Helper: 데이터베이스 마이그레이션 모듈, _get_connection(), QueryBuilder, Query Builder: 데이터베이스 쿼리 빌더 모듈

### Community 11 - "Strategy Orchestrator"
Cohesion: 0.12
Nodes (4): KRAOrchestrator, KRAOrchestrator: Autonomous Orchestrator (v9.3.7) - RI 기반 자산 분배기 (5-SLOT 투자 포트폴리, [Phase 4] KRA QUAD: Autonomous Orchestrator (v9.3.7)     - RI 기반 자산 분배기 (5-SLOT, [v9.3.7] RI 기반 자산 분배 알고리즘         5개의 SLOT에 자금을 자동 할당

### Community 12 - "Data Preprocessing (Polars)"
Cohesion: 0.23
Nodes (14): BaseModel, [v22.10] Polars 기반 고성능 데이터 전처리 엔진.     기존 Python 루프 기반의 클렌징을 벡터화 연산으로 대체하여 성능을 최, 내부용: 수치형 컬럼 클렌징 로직 적용, 당일 경주 결과를 바탕으로 트랙 바이어스(Standardized Time)를 계산합니다.          Args:             df:, API 응답을 Polars로 정제한 후 Pydantic 모델 리스트로 변환합니다.          Args:             results, KRA API 응답 리스트를 Polars DataFrame으로 변환하고 정규화합니다.          Args:             resul, from_api_item(), HorseMaster (+6 more)

### Community 13 - "Kedro Data Pipeline"
Cohesion: 0.17
Nodes (7): fetch_race_data(), SQLite 데이터베이스에 레이스 데이터 저장, API에서 레이스 데이터를 수집하여 DataFrame으로 반환, save_to_database(), create_pipeline(), Register the project's pipelines.      Returns:         A mapping from pipeli, register_pipelines()

### Community 14 - "API Client & Normalization"
Cohesion: 0.18
Nodes (7): Error Handler: API 에러 처리 모듈, 시스템 관리자에게 긴급 알림 이메일 발송, send_admin_email(), KRA_API_Client: KRA OpenAPI 통신 모듈, normalize_response(), Response Parser: API 응답 정규화 모듈, KRA API의 계층 구조를 안전하게 리스트로 평탄화합니다.      Args:         data: API로부터 수신한 원본 데이터 (di

### Community 15 - "Database Integrity Checks"
Cohesion: 0.52
Nodes (6): CheckResult, _default_db_path(), main(), _run(), _scalar(), _table_columns()

### Community 16 - "Database Recovery Logic"
Cohesion: 0.6
Nodes (5): main(), q_scalar(), report_year(), write_recovery_sql(), year_range()

### Community 17 - "Query Filtering Tests"
Cohesion: 0.47
Nodes (4): build_query_filter(), MockArgs, args: Namespace object containing year, month, quarter, start_date, end_date, test_filters()

### Community 18 - "Community 18"
Cohesion: 0.5
Nodes (2): autodoc_process_docstring(), remove_arrows_in_examples()

### Community 19 - "Rust Worker Integration"
Cohesion: 0.4
Nodes (2): RaceEntry, validate_race_data()

### Community 20 - "Yearly Integrity Validation"
Cohesion: 0.7
Nodes (4): check_year(), db_path(), main(), scalar()

### Community 21 - "Community 21"
Cohesion: 0.83
Nodes (3): main(), scalar(), table_columns()

### Community 22 - "Kedro Test Infrastructure"
Cohesion: 0.5
Nodes (2): This module contains example tests for a Kedro project. Tests should be placed, TestKedroRun

### Community 23 - "Community 23"
Cohesion: 0.5
Nodes (2): clean_config(), config의 경로를 테스트용 임시 디렉토리로 패치.

### Community 24 - "System Bootstrapper"
Cohesion: 0.67
Nodes (2): initialize(), KRA QUAD 프로젝트의 루트 경로를 시스템 경로에 등록합니다.      모든 실행 파일(Entry Point)의 최상단에서 호출되어 E402

### Community 25 - "Header Backfill Logic"
Cohesion: 1.0
Nodes (2): main(), scalar()

### Community 26 - "Community 26"
Cohesion: 1.0
Nodes (2): main(), _print_file()

### Community 27 - "Database Initialization"
Cohesion: 0.67
Nodes (2): init_database(), DATABASE_GUIDE.md (v27.0) 사양에 맞춰 SQLite 데이터베이스 및 테이블을 초기화합니다.

### Community 28 - "Community 28"
Cohesion: 0.67
Nodes (1): race_project file for ensuring the package is executable as `race-project` and

### Community 29 - "Community 29"
Cohesion: 1.0
Nodes (0): 

### Community 30 - "API Status Monitor"
Cohesion: 1.0
Nodes (0): 

### Community 31 - "Race Data Cleanup"
Cohesion: 1.0
Nodes (1): Assess DB cleanup scope - cancelled races, orphans, etc.

### Community 32 - "Global Project Settings"
Cohesion: 1.0
Nodes (1): Project settings. There is no need to edit this file unless you want to change v

### Community 33 - "API Integration Testing"
Cohesion: 1.0
Nodes (0): 

### Community 34 - "Community 34"
Cohesion: 1.0
Nodes (0): 

### Community 35 - "Community 35"
Cohesion: 1.0
Nodes (0): 

### Community 36 - "Community 36"
Cohesion: 1.0
Nodes (0): 

### Community 37 - "Community 37"
Cohesion: 1.0
Nodes (0): 

### Community 38 - "Security & Hot-Reload"
Cohesion: 1.0
Nodes (1): 환경 변수에서 JSON 기반 설정 로드 (보안 강화)

### Community 39 - "Community 39"
Cohesion: 1.0
Nodes (1): 파일로부터 설정을 로드하고 핫 리로드 처리 (TTL 지원)

### Community 40 - "Community 40"
Cohesion: 1.0
Nodes (1): Send administrative email notification.          Args:             subject: Emai

### Community 41 - "Community 41"
Cohesion: 1.0
Nodes (1): Send specific alert for size limit exceeded.

### Community 42 - "Community 42"
Cohesion: 1.0
Nodes (1): Send specific alert for download limit reached.

### Community 43 - "Model Training Interface"
Cohesion: 1.0
Nodes (1): 주어진 경주 단위 데이터 배열로 모델을 학습시킵니다.

### Community 44 - "Community 44"
Cohesion: 1.0
Nodes (1): 한 경주(Group)의 출전 마필 배열을 받아 점수나 순위 배열을 반환합니다.

### Community 45 - "Community 45"
Cohesion: 1.0
Nodes (1): 저장된 모델 가중치를 메모리로 불러옵니다.

### Community 46 - "Community 46"
Cohesion: 1.0
Nodes (1): 정제된 API 딕셔너리에서 통합 모델을 생성합니다.

### Community 47 - "Community 47"
Cohesion: 1.0
Nodes (0): 

### Community 48 - "Community 48"
Cohesion: 1.0
Nodes (1): 환경 변수에서 JSON 기반 설정 로드

### Community 49 - "Community 49"
Cohesion: 1.0
Nodes (0): 

### Community 50 - "Community 50"
Cohesion: 1.0
Nodes (0): 

### Community 51 - "Community 51"
Cohesion: 1.0
Nodes (0): 

### Community 52 - "Community 52"
Cohesion: 1.0
Nodes (0): 

### Community 53 - "Community 53"
Cohesion: 1.0
Nodes (0): 

### Community 54 - "Community 54"
Cohesion: 1.0
Nodes (0): 

### Community 55 - "Community 55"
Cohesion: 1.0
Nodes (0): 

### Community 56 - "Community 56"
Cohesion: 1.0
Nodes (0): 

### Community 57 - "Community 57"
Cohesion: 1.0
Nodes (0): 

### Community 58 - "Community 58"
Cohesion: 1.0
Nodes (0): 

### Community 59 - "Community 59"
Cohesion: 1.0
Nodes (0): 

## Knowledge Gaps
- **172 isolated node(s):** `KRA QUAD 프로젝트의 루트 경로를 시스템 경로에 등록합니다.      모든 실행 파일(Entry Point)의 최상단에서 호출되어 E402`, `Generic cache manager for handling file-based caching with TTL support.`, `Initialize cache manager.          Args:             cache_dir: Base cache direc`, `Sanitize and validate cache path to prevent directory traversal.`, `Generate full cache path with subdirectory structure.` (+167 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **Thin community `Community 29`** (2 nodes): `main()`, `apply_track_normalization.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `API Status Monitor`** (2 nodes): `main()`, `check_header_refresh_status.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Race Data Cleanup`** (2 nodes): `Assess DB cleanup scope - cancelled races, orphans, etc.`, `_check_weather_gaps.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Global Project Settings`** (2 nodes): `settings.py`, `Project settings. There is no need to edit this file unless you want to change v`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `API Integration Testing`** (2 nodes): `test_api_214.py`, `test_api_214()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 34`** (2 nodes): `test_api_214_v2.py`, `test_api_214_variants()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 35`** (2 nodes): `test_api_meets_jeju.py`, `test_api()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 36`** (2 nodes): `test_api_v_meets.py`, `test_api()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 37`** (2 nodes): `verify_api_214_fields.py`, `check_fields()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Security & Hot-Reload`** (1 nodes): `환경 변수에서 JSON 기반 설정 로드 (보안 강화)`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 39`** (1 nodes): `파일로부터 설정을 로드하고 핫 리로드 처리 (TTL 지원)`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 40`** (1 nodes): `Send administrative email notification.          Args:             subject: Emai`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 41`** (1 nodes): `Send specific alert for size limit exceeded.`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 42`** (1 nodes): `Send specific alert for download limit reached.`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Model Training Interface`** (1 nodes): `주어진 경주 단위 데이터 배열로 모델을 학습시킵니다.`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 44`** (1 nodes): `한 경주(Group)의 출전 마필 배열을 받아 점수나 순위 배열을 반환합니다.`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 45`** (1 nodes): `저장된 모델 가중치를 메모리로 불러옵니다.`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 46`** (1 nodes): `정제된 API 딕셔너리에서 통합 모델을 생성합니다.`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 47`** (1 nodes): `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 48`** (1 nodes): `환경 변수에서 JSON 기반 설정 로드`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 49`** (1 nodes): `check_db.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 50`** (1 nodes): `check_db_latest.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 51`** (1 nodes): `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 52`** (1 nodes): `check_features.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 53`** (1 nodes): `verify_features.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 54`** (1 nodes): `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 55`** (1 nodes): `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 56`** (1 nodes): `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 57`** (1 nodes): `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 58`** (1 nodes): `test_api_214_seoul.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 59`** (1 nodes): `test_new_key.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `KRA_DB_Helper` connect `Database Interface` to `Core Utilities & Helpers`, `Data Structure & Logic`, `Strategy Orchestrator`, `Community 5`?**
  _High betweenness centrality (0.251) - this node is a cross-community bridge._
- **Why does `KRA_API_Client` connect `Data Structure & Logic` to `Database Interface`, `Strategy Orchestrator`, `Community 4`?**
  _High betweenness centrality (0.221) - this node is a cross-community bridge._
- **Why does `load()` connect `Community 7` to `Data Structure & Logic`, `Community 4`, `Community 5`, `Configuration Management`?**
  _High betweenness centrality (0.116) - this node is a cross-community bridge._
- **Are the 32 inferred relationships involving `KRA_DB_Helper` (e.g. with `RaceDataItem` and `PredictionRequest`) actually correct?**
  _`KRA_DB_Helper` has 32 INFERRED edges - model-reasoned connections that need verification._
- **Are the 28 inferred relationships involving `KRA_API_Client` (e.g. with `KRA_API_Client` and `CacheManager`) actually correct?**
  _`KRA_API_Client` has 28 INFERRED edges - model-reasoned connections that need verification._
- **Are the 25 inferred relationships involving `RaceDataHelper` (e.g. with `KRA_DB_Helper` and `KRA_DB_Helper: 통합 데이터베이스 헬퍼 (리팩토링 버전) 개별 헬퍼 클래스를 조합하여 사용`) actually correct?**
  _`RaceDataHelper` has 25 INFERRED edges - model-reasoned connections that need verification._
- **Are the 25 inferred relationships involving `StatsHelper` (e.g. with `KRA_DB_Helper` and `KRA_DB_Helper: 통합 데이터베이스 헬퍼 (리팩토링 버전) 개별 헬퍼 클래스를 조합하여 사용`) actually correct?**
  _`StatsHelper` has 25 INFERRED edges - model-reasoned connections that need verification._