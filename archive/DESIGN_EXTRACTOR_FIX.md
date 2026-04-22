# Design: Feature Scaler Implementation

## 1. 아키텍처 변경안

### 1.1 `BaseFeatureExtractor` (core/features/base_extractor.py) 수정
- `scale_features` 인스턴스 메서드 정의.
- 입력: `Dict[str, Any]` (추출된 고밀도 피처 세트).
- 출력: `Dict[str, Any]` (스케일링된 피처 세트).

## 2. 세부 구현 전략
- 향후 스케일러(RobustScaler, StandardScaler 등)를 탑재할 수 있는 구조로 설계하되, 현재는 런타임 무결성을 위해 `return features`로 임시 구현한다.

## 3. 데이터 흐름
`KRAFeatureExtractor.build_advanced_features` -> `BaseFeatureExtractor.scale_features` -> `nodes.py` (DB Update).
