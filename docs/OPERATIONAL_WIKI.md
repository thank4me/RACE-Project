# 📅 KRA AI Quant Engine 주간 운영 위키 (OPERATIONAL WIKI)

v27.0 시스템의 주간 운영 사이클 및 데이터 관리 전략을 정의합니다.

---

## 1. 주간 운영 타임라인 (Weekly Cycle)

경마 데이터의 생명 주기에 맞춘 운영 프로세스입니다.

| 요일 | 주요 작업 | Kedro 노드 / 명령 | 비고 |
| :--- | :--- | :--- | :--- |
| **수/목요일** | **출전표(Entry) 수집** | `fetch_race_data_node` | 순위(`ord`)가 없는 초기 데이터 적재 |
| **목요일 밤** | **예측 실행 (Inference)** | `predict_node` (예정) | 학습된 모델로 주말 경주 서열 예측 |
| **금/토/일** | **실시간 운영** | - | 예측 리포트 기반 퀀트 전략 실행 |
| **일요일 밤** | **결과(Result) 업데이트** | `fetch_race_data_node` | 확정 순위 및 배당 데이터를 DB에 반영 |
| **월요일** | **재학습 (Training)** | `train_model_node` | 최신 데이터를 포함하여 모델 업데이트 |

---

## 2. 과거 데이터 소급 (Backfill) 전략

2022년 1월 1일부터 현재까지의 데이터를 확보하기 위한 단계별 가이드입니다.

### 2.1 배치 수집 (Batch Collection) 가이드
데이터 안정성을 위해 1개월 단위로 끊어서 수집하는 것을 권장합니다.

1.  `conf/base/parameters.yml` 수정:
    ```yaml
    start_date: "20220101"
    end_date: "20220131"
    ```
2.  수집 및 적재 실행:
    ```powershell
    kedro run --nodes "fetch_race_data_node,ingest_to_db_node"
    ```

### 2.2 대량 수집 시 주의사항
- **API 할당량**: OpenAPI의 일일 호출 제한을 초과하지 않도록 주의하십시오.
- **오류 복구**: 수집 중 오류 발생 시 `info.log`를 확인하여 누락된 날짜만 다시 시도하십시오.
- **데이터 중복**: Primary Key(날짜, 트랙, 경주번호, 출전번호)를 통해 중복 적재는 자동 방지(`INSERT OR REPLACE`)됩니다.

---

## 3. 데이터 품질 관리 (Data Quality)

- **마체중(weight)**: `451(-7)`과 같은 문자열은 파이프라인에서 자동으로 `451.0`으로 정제되어 적재됩니다.
- **인코딩**: 윈도우 환경 특성을 고려하여 `cp949`와 `utf-8` 범용 인코딩을 지원합니다.

---

**Last Updated**: 2026-04-17  
**Division**: Antigravity AI Engine Division  
**Version**: v27.0 (Stable)
