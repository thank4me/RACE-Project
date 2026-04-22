# KRA v28 Operational Guide

본 문서는 KRA AI 시스템의 공식 운영 절차를 정의합니다.
운영 단일화 원칙에 따라 공식 실행 경로는 `race_project`입니다.

## 1. Official Operation Policy

- Official runtime path: `race_project`
- Primary orchestration: Kedro pipeline (`kedro run`)
- Database source of truth: `db/KRA_QUAD.db`
- `scripts/` 경로는 과도기 호환용이며 점진적으로 `race_project`로 이관합니다.
- 이관 세부 규칙은 `docs/SCRIPTS_MIGRATION_POLICY.md`를 따릅니다.

## 2. End-to-End Runtime Flow

1. 데이터 수집/검증/적재 실행 (Kedro)
2. 피처 전처리 및 4-Layer 반영
3. 모델 학습 및 평가
4. 결과 리포트 산출

## 3. Standard Commands

### 3.1 Kedro Full Run (Official)
```powershell
cd race_project
kedro run
```

### 3.2 Model Train/Report (Compatibility Path)
```powershell
cd ..
python scripts/training/train_ranker.py --mode train --start 20220101 --end 20260412 --output ranker_model_v28_weighted.pkl
python scripts/training/train_ranker.py --mode report --output ranker_model_v28_weighted.pkl
```

## 4. Integrity and Quality Gates

- Raw parsing gate: encoding/field normalization 통과
- Validation gate: 필수 컬럼/타입 체크
- DB gate: 배치 저장 성공 및 키 무결성 확인
- Feature gate: 4-Layer 누락률 허용치 이내
- Model gate: 기준 지표(`NDCG@4`, `Top-1`) 미달 시 배포 보류

## 5. Operations Checklist

- 실행 전:
  - 환경 활성화 및 의존성 확인
  - DB 파일 접근 가능 여부 확인
- 실행 중:
  - 로그(`logs/`) 및 오류 재시도 확인
- 실행 후:
  - `reports/` 산출물 확인
  - `models/` 모델 파일 생성 확인
  - 핵심 지표 기준 충족 여부 확인

## 6. Incident Handling

- 수집 실패: API 응답/인코딩 오류 로그 확인 후 재실행
- 적재 실패: DB 잠금/스키마 불일치 점검
- 학습 실패: 피처 누락/버전 불일치(sklearn 등) 점검

---

Managed by Antigravity AI Engine Division  
Updated: 2026-04-18
