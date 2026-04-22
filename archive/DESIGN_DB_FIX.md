# Design: Database Schema Alignment (v27.0)

## 1. 아키텍처 변경안

### 1.1 `RaceDataHelper` (core/db/race_helper.py) 수정
- `_init_schema` 메서드의 `CREATE TABLE IF NOT EXISTS race_entries` 쿼리에 아래 컬럼들을 추가:
    - `elo_rating`, `latent_ability`, `uncertainty`
    - `early_speed_score`, `mid_stamina_score`, `final_sprint_score`
    - `elo_uncertainty_interaction`, `payload_weight_interaction`, `pace_congestion_index`
    - `rust_optimized_feature_1`, `rust_optimized_feature_2`

### 1.2 `KRAFeatureExtractor` (core/feature_extractor.py) 수정
- `core.features.utils`로부터 아래 함수들을 임포트하도록 추가:
    - `calculate_stability_score`, `calculate_competition_intensity`, `calculate_gate_position_score`

### 1.3 마이그레이션 전략
- 사용자가 터미널에서 즉시 실행할 수 있는 `ALTER TABLE` 명령 세트를 제공한다.
- SQLite는 여러 컬럼을 한 번의 `ALTER TABLE`로 추가하는 것을 지원하지 않으므로(버전에 따라 다름), 개별 실행 또는 스크립트 기반 처리를 권장한다.

## 2. 데이터 흐름
1. `RaceDataHelper` 초기화 시 최신 스키마 정의 확인.
2. (필요 시) 마이그레이션 명령 실행을 통해 기존 DB 구조 업데이트.
3. `preprocess_data` 노드 실행 -> `update_race_entry_features_batch` 호출 -> 정상적으로 DB 업데이트 수행.

## 3. 보안 및 안정성
- `ALTER TABLE` 명령은 기존 데이터를 유지하면서 스키마만 확장하므로 안전함.
- `RaceDataHelper`의 `UPDATE` 문에서 사용되는 바인딩 변수명과 일치하는지 재검증.
