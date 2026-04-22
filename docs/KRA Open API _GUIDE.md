# 🐎 KRA Open API 실전 가이드 (v22.12)

한국마사회(KRA) 공공데이터를 활용하여 퀀트 엔진을 구축할 때 필요한 실전 노하우와 트러블슈팅 가이드입니다.

## 1. API 주소 및 공통 규칙

- **Base URL**: `https://apis.data.go.kr/B551015`
- **인증 방식**: ServiceKey (Query Parameter)
- **인증키 사용 규칙**: 반드시 **일반 인증키(Decoding)** 버전 사용. Python `requests` 라이브러리가 Encoding 키를 이중 인코딩하여 `401 Unauthorized`가 발생하므로, 포털에서 **Decoding 버전**을 복사하여 `.env`에 저장해야 함.
- **필수 공통 파라미터**:
  - `_type=json`: 미지정 시 XML로 응답 (단, 일부 호출에서는 지정해도 XML로 오는 경우가 있으므로 **XML 파서 구비 필수**)
  - `pageNo`, `numOfRows`: 페이지네이션

## 2. API별 우선순위 및 상태 (Current Status)

| 우선순위 | API ID | 기능 | 현재 상태 | 비고 |
| :--- | :--- | :--- | :--- | :--- |
| **P0** | `API4_3` | **경주결과 상세** | **Working** | `rc_date`, `meet` 필수. 가장 안정적. **CacheManager 적용(날짜+meet 기준)** |
| **P1** | `API26_2` | **출전표 상세** | **Working** | `entrySheet_2` 호출 필수. `rcDate` 파라미터 사용. |
| **P2** | `API214_1`| **경주성적(Historical)**| **Working** | **과거 데이터(Ghost Races) 복구용.** 날씨, 주로, 성적 통합 제공. **v22.12부터 CacheManager 적용** |

## 3. 경마장 코드(Meet) 주의사항 ⚠️

**API마다 경마장 코드가 다릅니다! 반드시 구분하여 사용하세요.**

| 경마장 | `API4_3` (기존) | `API214_1` / `API227` (신규) |
| :--- | :---: | :---: |
| 서울 | `1` | `1` |
| 부산경남 | `2` | **`3`** |
| 제주 | `3` | **`2`** |

## 4. 치명적 에러 및 해결 방법 (Troubleshooting)

### ❌ `403 Forbidden` (권한 오류)
- **원인**: `http` 프로토콜을 사용했거나, 해당 API에 접근 권한이 없는 키를 사용함.
- **해결**:
  - 반드시 **`https://`** 주소를 사용하십시오. (API214_1 등 최신/확장 API 필수)
  - `_type=json` 파라미터와 소문자 `serviceKey` 조합을 우선 사용하십시오.

### ❌ `401 Unauthorized`
- **원인**: `.env`에 **Encoding 키**를 저장하면 Python이 이를 이중 인코딩하여 인증 실패.
- **해결**: 공공데이터포털에서 **'일반 인증키(Decoding)'** 버전을 복사하여 `.env`에 저장.

### ❌ `429 Too Many Requests` (일일 쿼터 초과)
- **원인**: API 214_1의 일일 트래픽 한도(3,000건) 초과.
- **해결**:
  - 보조 API 키로 교체하거나, 자정 이후 쿼터 초기화 대기.
  - **`API4_3`은 별도 쿼터**를 사용하므로, 복구 스크립트에서 `--api 4_3` 옵션으로 즉시 전환 가능.

### ❌ `500 Internal Server Error` (데이터 부재)
- **원인**: 해당 날짜에 데이터가 없거나, 경마장 코드(`meet`)가 잘못됨.
- **해결**: 위의 경마장 코드 표 참고.

### ❌ `JSONDecodeError`
- **해결**: 응답 텍스트가 `<?xml` 으로 시작하는지 체크하여 XML 파서로 Fallback 처리.

## 5. 데이터 정제 노우하우 (Data Cleaning)

1.  **날씨 및 주로 상태 (`API214_1`)**:
    - `track`: `건조 (3%)`와 같이 함수율이 포함되어 옴.
    - **추출**: 정규표현식 `(\d+)%`를 사용하여 함수율 숫자만 분리 가능.
2.  **마체중(`wgHr`)**: `472(0)` 또는 `480(-3)` 형태. `split('(')[0]` 사용.
3.  **기록 누락(`-`)**: 취소 경주는 `0.0`으로 치환.
4.  **경주 기록(`rcTime`)**: `1:16.6` 형태 → `m * 60 + s` 로 초 단위 변환 필요.

## 6. Ghost Races 복구 가이드 (v22 Recovery Strategy)

장기 복구 작업에는 `race_project/scripts/recover_ghost_races_from_api_214.py` (v4.0)을 사용합니다.

```powershell
# 헤더+성적 동시 복구 (API214_1, 쿼터 제한 있음)
python race_project/scripts/recover_ghost_races_from_api_214.py --mode all-missing --api 214 --limit 2000 --order DESC --execute

# 성적 전용 복구 (API4_3 캐시 활용, 빠름, 별도 쿼터)
python race_project/scripts/recover_ghost_races_from_api_214.py --mode all-missing --api 4_3 --limit 2000 --order ASC --execute --start-date 20230101

# 자동 모드: 214 먼저 시도 후 실패 시 4_3으로 자동 전환 (권장)
python race_project/scripts/recover_ghost_races_from_api_214.py --mode all-missing --api auto --limit 2000 --order ASC --execute
```

### 복구 스크립트 주요 옵션
| 옵션 | 설명 |
| :--- | :--- |
| `--mode ghost` | `extra_json` 태그가 있는 유령 경기만 복구 |
| `--mode all-missing` | 성적이 0건인 모든 과거 경주 복구 (권장) |
| `--api 214` | API214_1 사용 (헤더+성적 동시) |
| `--api 4_3` | API4_3 사용 (성적 전용, 빠름) |
| `--api auto` | 214 실패 시 4_3으로 자동 fallback |
| `--order DESC` | 최신 데이터부터 역순 복구 |
| `--order ASC` | 오래된 데이터부터 복구 |

## [v22.12] API214_1: 한국마사회 경주성적정보 (Historical Results)
- **URL**: `https://apis.data.go.kr/B551015/API214_1/RaceDetailResult_1`
- **Purpose**: 과거에 누락된 경주 수집(Ghost Race Recovery) 및 헤더 정보(날씨, 주로) 정밀 복구.
- **Key Params**: `rc_date`, `meet` (주의: API214_1 전용 meet 맵핑 사용).
- **Strategy**: `API4_3` 캐시가 없을 시 최후의 보루(Fallback)로 사용하며, 일일 쿼터 제한이 엄격하므로 제한적으로 사용.

## [v22.14] API227: 한국마사회 경주별 상세 성적표
- **URL**: `http://apis.data.go.kr/B551015/API227/raceResultDetail`
- **Purpose**: 경주별 전체 순위 및 개별 마필의 상세 기록(구간 기록 등) 확인.
- **Note**: 현재 프로젝트에서는 `API4_3` 캐시 데이터를 통한 로컬 복구를 우선시하며, 보조 도구로 활용.

---

## 🛠️ API 활용 전략 (Integrated Strategy)
1.  **Main (API4_3)**: 일상적인 주말 경주 결과 수집 및 영구 캐싱.
2.  **Recovery (API214_1)**: 유령 경주(Ghost Races) 및 수 개월 이전의 과거 데이터 복구 시 사용.
3.  **Local Supplementation**: `API4_3` 캐시 내의 `track`, `wgHr` 텍스트 필드를 파싱하여 함수율과 마체중을 수집 (API 호출 최소화).
*마지막 업데이트: 2026-04-19 (v22.12 - Dual API Recovery, CacheManager 통합, 인증키 가이드 추가)*
