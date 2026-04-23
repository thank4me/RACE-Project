# Module Context

고루틴 기반 병렬 데이터 수집기 및 실시간 배당률 폴링 모듈입니다. KRA Open API 호출, 페이지 스크래핑, 실시간 데이터 스트리밍을 담당합니다.

# Tech Stack & Constraints

- Language: Go 1.26+
- Concurrency Pattern: Worker Pool + Semaphore (동시 요청수 32개 제한)
- Output Format: Parquet v2 (Kedro 카탈로그 100% 호환)

# Implementation Patterns

- 모든 API 클라이언트 로직은 기존 Python `core/api_client.py` 와 출력 결과 바이트 단위 일치를 보장합니다.
- 오류 발생시 자동 재시도 로직은 지수 백오프를 적용하며 최대 3회까지 시도합니다.
- 수집 진행률과 상태는 별도의 모니터링 채널로 외부에 노출합니다.

# Local Golden Rules

- Do: 항상 Rate Limit을 준수하며 KRA 서버에 부하를 주지 않도록 설계합니다.
- Do: 모든 수집 데이터는 반드시 원본 그대로 저장한 후 후처리 단계에서 변환합니다.
- Don't: 수집기 내부에서 어떠한 데이터 변환이나 필터링도 수행하지 마십시오.
- Don't: 절대 동시 요청수를 32개 이상으로 늘리지 마십시오.