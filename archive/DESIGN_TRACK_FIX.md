# Design: Robust Track State Parsing

## 1. 아키텍처 변경안

### 1.1 `nodes.py` (race_project/src/race_project/nodes.py) 수정
- `re` (정규표현식) 모듈을 사용하여 `moisture` 파싱 로직 강화.
- `re.search(r"(\d+\.?\d*)", str_value)` 패턴 적용.

## 2. 세부 구현
```python
import re
match = re.search(r"(\d+\.?\d*)", track_str)
moisture = float(match.group(1)) if match else 0.0
```

## 3. 데이터 흐름
`r.track_state` (DB) -> `row.get("track")` -> `Regex Parsing` -> `moisture (float)`.
