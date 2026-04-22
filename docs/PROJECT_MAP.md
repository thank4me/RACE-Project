# 🗺️ KRA Horse Racing AI System Project Map (v28.0)

본 문서는 `uv` 가상환경과 고도화된 정제 로직이 통합된 v28.0 시스템의 전체 구조를 정의합니다.

## 📂 Directory Structure

```text
root/
├── .venv/                   # [Env] uv 기반 고성능 가상환경
├── core/                    # [Core] 시스템 핵심 공유 라이브러리
│   ├── db/
│   │   └── race_helper.py   # v28.0 4-Layer 대응 DB 인터페이스
│   ├── api_client.py        # KRA OpenAPI (Universal Parser & Cache)
│   ├── db_helper.py         # SQLite3 영속성 매니저
│   └── utils.py             # 데이터 정제(Moisture/Weight) 유틸리티
├── race_project/            # [Pipeline] Kedro 데이터 파이프라인 엔진
│   ├── src/race_project/
│   │   ├── nodes.py         # 수집/적재/학습/평가 노드
│   │   └── pipeline.py      # 파이프라인 오케스트레이션
│   ├── conf/                # 파이프라인 설정 (Parameters, Catalog)
│   ├── scripts/             # 데이터 무결성 검증 및 복구 유틸리티
│   └── data/                # 중간 데이터 저장소
├── rust_worker/             # [Performance] 고성능 Rust 데이터 워커
├── db/                      # [Persistence] SQLite3 데이터베이스 저장소
│   └── KRA_QUAD.db          # 최종 정제 데이터 (함수율 100% 확보)
├── docs/                    # [Docs] 최신 문서 (ARCHITECTURE, DATABASE 등)
├── archive/                 # [Archive] 과거 설계 문서 및 레거시 보관소
├── models/                  # 학습된 모델 가중치 (.pkl)
└── logs/                    # 시스템 실행 로그
```

## 🎭 주요 레이어 역할 (Layer Roles)

### 1. Unified Core Layer (`core/`)
- 모든 파이프라인에서 공유하는 핵심 모듈을 제공하며, 특히 비정형 텍스트(함수율, 마체중)의 정규화 파싱을 전담합니다.

### 2. Pipeline Orchestration (`race_project/`)
- Kedro 기반의 표준화된 파이프라인을 운영하며, `scripts/` 내의 도구를 통해 데이터 무결성을 주기적으로 관리합니다.

### 3. Maintenance Logic (Recover & Cleanup)
- `recover_ghost_races_from_api_214.py`를 활용하여 과거 누락 성적을 복구하고, 실제 결과가 없는 유령 경주를 정제합니다.

## 🔄 데이터 흐름 (Data Flow - v28.0)

1.  **Collect**: OpenAPI 및 로컬 캐시(`API4_3`)에서 데이터를 수집합니다.
2.  **Cleanse**: `utils.py`를 통해 텍스트 내 수치(함수율, 체중)를 100% 추출하여 정제합니다.
3.  **Persist**: `INSERT OR REPLACE` 방식으로 4-Layer SQLite DB에 적재합니다.
4.  **Refine**: 유효 성적 0건인 유령 레코드를 삭제(`--cleanup`)하여 노이즈를 제거합니다.
5.  **Train**: 정제된 고품질 데이터셋을 바탕으로 AI 모델을 학습합니다.

---

**Last Updated**: 2026-04-20  
**Managed by Antigravity AI Engine Division**  
**Version**: v28.0 "The Hardened Data Era"
