# KRA Horse Racing AI: LTR 모델 및 시뮬레이션 시스템 설계 (Design Specs)

## 1. 개요
데이터 파이프라인(가공 → 병합) 이후, LightGBM Classifier 이진 분류를 버리고 **LightGBM Ranker (Learning to Rank)** 기반 시스템으로 마이그레이션하는 기술 설계서.

## 2. 모듈별 기술 책임 설계

### 2-1. 학습 데이터 구성 모듈 (nodes.py의 `train_model`)
LTR 학습을 위해서는 단순히 `X`와 `y` 외에 "경주별 그룹(Group)" 정보가 필수적이다.
*   **Group Query 구축**: 각 데이터프레임 행을 경주 ID(`race_date_track_code_rc_no` 등) 기준으로 세팅하고, 경주당 배정된 출전마 수(10~14두 등)를 그룹 배열(`group`)로 넘겨야 함.
*   **Target (y) 재설정**: 1등 여부(0/1)가 아닌 순위 역순 스코어 (예: 1등=4점, 2등=3점, 3등=2점, 4등이하=0점)를 타깃 레이블(Label)로 설정하여 등수간 차등 중요도 학습 유도.

### 2-2. LTR 알고리즘 환경
*   **프레임워크**: `scikit-learn` 호환 API가 아닌 Native LightGBM 라이브러리의 `lgb.Dataset` 구성 (그룹 처리가 더 효율적).
*   **목적 함수(Objective)**: `lambdarank` (마필간 우열 비교 확률화).
*   **평가 지표 자동 튜닝 기반**: NDCG (Normalized Discounted Cumulative Gain).

### 2-3. 베팅 시뮬레이션 및 평가 모듈 (nodes.py의 `evaluate_model`)
예측이 끝난 테스트 세트를 받아 다음의 "커스텀 지표(승식)"별 적중률을 도출하는 평가 함수 설계.

#### [평가 알고리즘 (백테스터 설계)]
1. 각 경주별로 예측된 점수(Score) 기준 내림차순 정렬 (`Predicted_Rank`).
2. 탑 4마리를 변수에 할당 (`축`=1st, `권`=2nd, `복`=3rd, `방`=4th).
3. **세부 적중 시뮬레이션 로직**:
    *   **개별 입상률 (Top 3)**: `축`, `권`, `복`, `방` 각각이 실제 `ord` <= 3 에 진입했는가 (비율 집계).
    *   **복승 (Quinella) - 축-권**: Set(`축`, `권`) 마필이 실제 경주에서 1, 2위를 독식했는가.
    *   **복연승 (Quinella Place) - 축-복 / 권-복**: Set(`축`, `복`) 혹은 Set(`권`, `복`) 마필이 실제 경주에서 3등 이내에 모두 진입했는가.
    *   **삼복승 (Trio) - 축-권-복**: Set(`축`, `권`, `복`) 세 마리가 모두 실제 3등 이내를 독식했는가.
    *   **방어 효과 (Insurance)**: `축-권-복` 중심의 주력 복/삼복승이 실패(정배당 실패)한 경주 중에서, `방` 마필이 3착 내에 진입하여 베팅 손실을 수익(방어)으로 만회해 주었는가. (분모: 정배 실패 경주, 분자: 방어마 3착 내 진입 경주)

#### [결과 리포트 출력 포맷]
기존 `classification_report.json` 대신 베팅 ROI(기대치) 중심 리포트 생성 (`eval_reports/betting_simulation.json`).
- `Total_Races`: 시뮬레이션 경주 수
- `Accuracy_Chuk_Win`: 단승 축 적중률
- `Accuracy_Chuk_Gwon_Quinella`: 축-권 복승 적중률
- `Accuracy_Chuk_Gwon_Bok_Trio`: 삼복승 적중률
- `Insurance_Cover_Rate`: 이변 발생 경주 중 방어마의 세이브 비율.

## 3. 구현 마일스톤
1.  **Phase 1**: `nodes.py`에서 `Train_Model`을 `LGBMRanker`와 `group` 생성이 가능하도록 리팩토링.
2.  **Phase 2**: `evaluate_model`을 단순 `accuracy_score` 산출에서 "베팅 시뮬레이션 리포트 도출기"로 전면 교체.
3.  **Phase 3**: 시뮬레이션 실행 및 1차(Baseline) 승식별 적중 타율 점검.
