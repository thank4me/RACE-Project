# Design: NaN Handling in Data Preprocessing

## 1. 아키텍처 변경안

### 1.1 `nodes.py` (race_project/src/race_project/nodes.py) 수정
- 데이터 추출 및 변환 로직에 `safe_int`, `safe_float` 패턴 적용.
- `row.get()` 결과를 바로 `int()`로 감싸는 대신 결측 검사 로직 추가.

### 1.2 구현 예시 (Inline)
```python
distance = int(row.get("rcDist")) if pd.notna(row.get("rcDist")) else 0
```

## 2. 데이터 흐름
1. DB로부터 데이터 로드 (일부 컬럼은 NaN일 가능성 있음).
2. `preprocess_data` 내부 루프에서 안전한 타입 변환 수행.
3. 유효한 데이터로 피처 추출 진행.

## 3. 보안 및 안정성
- 잘못된 데이터(NaN)를 0으로 치환하여 분석에 참여시키되, 모델이 이를 인식할 수 있도록 함 (또는 가공 제외 로직 검토).
