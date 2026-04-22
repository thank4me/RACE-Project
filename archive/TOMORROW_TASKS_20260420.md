# 📋 내일 작업 목록 (2026-04-20) — KRA DB 정규화 완료

> **작성일**: 2026-04-19  
> **배경**: 오늘(04-19) KRA API 쿼터 소진 또는 키 이슈로 헤더 복구 중단.  
> 내일 API 리셋(자정 이후) 후 아래 순서대로 진행.

---

## 🔴 Step 0. API 키 정상 여부 먼저 확인

```powershell
cd c:\Work\RACE
.\venv\Scripts\activate

# API 연결 테스트 (최근 날짜로 간단 조회)
python core/api_client.py --api test
```

**정상**: `[1. 전국 경주기록 API(API4_3) 응답]` 아래에 경주 데이터 출력  
**비정상**: `403 Forbidden` → data.go.kr 포털 로그인 후 서비스 키 재발급 필요

> 📎 포털: https://www.data.go.kr → 마이페이지 → 개발계정 → KRA 마사회 API

---

## 🟡 Step 1. 서울 12월 특별경주 헤더 복구 (우선순위 HIGH)

**대상**: 2025년 12월 서울 rc_no 10~11 (11건)

```powershell
# 방법 A: API4_3 시도 (먼저)
python race_project/scripts/refresh_backfilled_headers_from_api.py `
  --limit 20 --start-date 20251201 --order ASC

# 결과 확인 후 실제 적용
python race_project/scripts/refresh_backfilled_headers_from_api.py `
  --limit 20 --start-date 20251201 --order ASC --execute
```

```powershell
# 방법 B: API4_3 실패 시 API214_1로 전환
python race_project/scripts/recover_ghost_races_from_api_214.py `
  --api 214 --mode ghost --start-date 20251201 --end-date 20251231 --limit 20

# 실제 적용
python race_project/scripts/recover_ghost_races_from_api_214.py `
  --api 214 --mode ghost --start-date 20251201 --end-date 20251231 --limit 20 --execute
```

**예상 결과**: `refreshed_success= 11` 또는 `Success: 11 / Targets: 11`

---

## 🟡 Step 2. 2025년 10~11월 헤더 복구 (weather/track_state 누락)

**대상**: 약 170건 (2025년 10~11월 전 경마장)

```powershell
# Dry-run 확인
python race_project/scripts/refresh_backfilled_headers_from_api.py `
  --limit 200 --start-date 20251001 --end-date 20251130 --order ASC

# 적용
python race_project/scripts/refresh_backfilled_headers_from_api.py `
  --limit 200 --start-date 20251001 --end-date 20251130 --order ASC --execute
```

---

## 🟡 Step 3. 2026년 4월 헤더 복구 (최신 데이터)

**대상**: 약 39건 (2026년 4월 weather/track_state 누락)

```powershell
python race_project/scripts/refresh_backfilled_headers_from_api.py `
  --limit 50 --start-date 20260401 --order ASC

python race_project/scripts/refresh_backfilled_headers_from_api.py `
  --limit 50 --start-date 20260401 --order ASC --execute
```

---

## 🟢 Step 4. (선택) win_odds 복구 — 2026년

**대상**: 2026년 과거 경주 중 win_odds=0 (취소경주 제외 실제 복구 가능 건)

```powershell
# 먼저 취소경주 제외 실제 복구 가능 건수 확인
sqlite3 c:/Work/RACE/db/KRA_QUAD.db "
SELECT count(*) 
FROM race_entries e
JOIN races r ON e.race_date=r.race_date AND e.track_code=r.track_code AND e.rc_no=r.rc_no
WHERE (e.win_odds = 0 OR e.win_odds IS NULL)
  AND e.race_date BETWEEN '20260101' AND '20260418'
  AND EXISTS (SELECT 1 FROM race_results rr 
              WHERE rr.race_date=e.race_date AND rr.track_code=e.track_code 
                AND rr.rc_no=e.rc_no AND rr.ord=1);
"
```

> ⚠️ win_odds가 모델 피처로 직접 사용되지 않으면 **생략 가능**.

---

## ✅ Step 5. 최종 무결성 검증

모든 복구 완료 후 실행:

```powershell
sqlite3 c:/Work/RACE/db/KRA_QUAD.db "
SELECT '=== 최종 DB 상태 ===' as info;
SELECT 
  substr(race_date,1,4) as year,
  count(*) as total_races,
  sum(CASE WHEN distance IS NULL OR distance=0 THEN 1 ELSE 0 END) as missing_dist,
  sum(CASE WHEN weather IS NULL OR weather='' THEN 1 ELSE 0 END) as missing_weather
FROM races
GROUP BY year ORDER BY year;

SELECT '고아 레코드:' as info, count(*) as cnt
FROM race_results rr
WHERE NOT EXISTS (
  SELECT 1 FROM race_entries re
  WHERE re.race_date=rr.race_date AND re.track_code=rr.track_code AND re.rc_no=rr.rc_no
);

SELECT 'finish_time=0 잔여:' as info, count(*) FROM race_results WHERE finish_time=0.0;
"
```

**목표 수치**:

| 지표 | 현재 | 목표 |
|:---|:---:|:---:|
| 고아 레코드 | 0건 ✅ | 0건 |
| finish_time = 0 | 0건 ✅ | 0건 |
| 2025.10~12 missing_weather | ~170건 | 0건 |
| 2026.04 missing_weather | ~39건 | 0건 |
| 서울 12월 특별경주 헤더 | 11건 | 0건 |

---

## 📊 오늘(04-19) 완료된 작업 요약

| 작업 | 결과 |
|:---|:---:|
| 고아 레코드 116건 삭제 (복구 스크립트 부산물) | ✅ 완료 |
| finish_time=0 → NULL 변환 (2,214건) | ✅ 완료 |
| nodes.py INNER JOIN → LEFT JOIN (대체마 포함) | ✅ 완료 |
| 서울 12월 특별경주 헤더 복구 | ❌ API 쿼터 소진 → 내일 |
| 2025.10~12 weather 복구 | ❌ 내일 진행 |
| 2026.04 weather 복구 | ❌ 내일 진행 |

---

## ⚠️ 주의사항

- **API 쿼터**: KRA API는 일일 호출 한도 있음. Step 0 확인 필수
- **rc_no 10~11**: 서울 특별경주로 캐시 없음 → 반드시 API 호출 필요
- **API214_1 vs API4_3**: 403 에러 시 둘 다 실패하면 서비스 키 재발급 필수
- **대체마 1,111건**: 정상 보존 상태 (삭제 금지)
- **캐시 위치**: `c:\Work\RACE\C__Work_RACE_data_cache_api\race_results\`
