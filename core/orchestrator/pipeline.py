"""
Orchestrator Pipeline Module
파이프라인 실행 로직 분리
"""

import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def print_progress(
    current: int, total: int, prefix: str = "", suffix: str = ""
) -> None:
    """
    진행 상황 출력

    Args:
        current: 현재 진행 수
        total: 총 작업 수
        prefix: 접두사
        suffix: 접미사
    """
    try:
        if total > 0:
            ratio = current / total
            percent = int(ratio * 100)
            bar_length = 20
            filled_length = int(bar_length * ratio)
            bar = "█" * filled_length + "-" * (bar_length - filled_length)

            status = f"{prefix} |{bar}| {percent}% {suffix}"
            if current == total:
                status += " ✓"

            print(status, end="\r" if current < total else "\n")
    except Exception as e:
        logger.error(f"Error printing progress: {e}")


def build_horse_data(
    db_helper: Any, hr_no: str, race_date: str, track_code: str, rc_no: int
) -> Dict[str, Any]:
    """
    마필 데이터 빌드

    Args:
        db_helper: 데이터베이스 헬퍼
        hr_no: 마필 번호
        race_date: 경주 날짜
        track_code: 트랙 코드
        rc_no: 경주 번호

    Returns:
        마필 데이터 딕셔너리
    """
    try:
        # 기본 정보
        horse_data = {
            "hr_no": hr_no,
            "race_date": race_date,
            "track_code": track_code,
            "rc_no": rc_no,
        }

        # 역사적 데이터
        try:
            historic_records = db_helper.get_historical_results(
                hr_no, race_date, track_code
            )
            horse_data["historic_records"] = historic_records
        except Exception as e:
            logger.error(f"Failed to get historical records for {hr_no}: {e}")
            horse_data["historic_records"] = []

        # 최근 성적
        recent_3 = []
        for record in historic_records[:3]:
            recent_3.append(record.get("ord", 99))
        horse_data["recent_3_races"] = recent_3

        # 말 상태
        horse_state = db_helper.get_horse_state_at(hr_no, race_date, track_code, rc_no)
        if horse_state:
            horse_data.update(
                {
                    "rating": horse_state.get("rating", 0),
                    "weight": horse_state.get("weight", 0.0),
                    "payload": horse_state.get("payload", 0.0),
                }
            )

        return horse_data

    except Exception as e:
        logger.error(f"Failed to build horse data for {hr_no}: {e}")
        return {}


def get_recommendation(
    features: Dict[str, Any], strategy: str = "balanced"
) -> Dict[str, Any]:
    """
    추천 생성

    Args:
        features: 피처 딕셔너리
        strategy: 전략 ('aggressive', 'balanced', 'conservative')

    Returns:
        추천 딕셔너리
    """
    try:
        # 기본 추천 구조
        recommendation = {
            "strategy": strategy,
            "confidence": 0.0,
            "notes": [],
            "betting_amount": 0,
            "expected_return": 0.0,
        }

        # 전략별 추천 로직
        if strategy == "aggressive":
            if features.get("win_prob", 0) > 0.3:
                recommendation["confidence"] = min(0.9, features["win_prob"] * 1.5)
                recommendation["betting_amount"] = 10000
                recommendation["expected_return"] = (
                    features["win_prob"] * features["avg_payout"]
                )
                recommendation["notes"].append("High win probability detected")

        elif strategy == "balanced":
            if features.get("win_prob", 0) > 0.2:
                recommendation["confidence"] = features["win_prob"] * 1.2
                recommendation["betting_amount"] = 5000
                recommendation["expected_return"] = (
                    features["win_prob"] * features["avg_payout"] * 0.8
                )
                recommendation["notes"].append("Moderate win probability")

        elif strategy == "conservative":
            if features.get("win_prob", 0) > 0.4:
                recommendation["confidence"] = features["win_prob"] * 0.8
                recommendation["betting_amount"] = 2000
                recommendation["expected_return"] = (
                    features["win_prob"] * features["avg_payout"] * 0.6
                )
                recommendation["notes"].append("High confidence conservative bet")

        # 추가 노트
        if features.get("pace_consistency", 0) > 0.8:
            recommendation["notes"].append("Consistent pace pattern")

        if features.get("synergy_score", 0) > 0.7:
            recommendation["notes"].append("Strong jockey-trainer synergy")

        return recommendation

    except Exception as e:
        logger.error(f"Failed to generate recommendation: {e}")
        return {
            "strategy": strategy,
            "confidence": 0.0,
            "notes": [f"Error generating recommendation: {e}"],
            "betting_amount": 0,
            "expected_return": 0.0,
        }


def process_race(
    orchestrator: Any,
    race_date: str,
    track_code: str,
    rc_no: int,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    단일 경주 처리

    Args:
        orchestrator: 오케스트레이터 인스턴스
        race_date: 경주 날짜
        track_code: 트랙 코드
        rc_no: 경주 번호
        dry_run: 드라이런 모드

    Returns:
        처리 결과 딕셔너리
    """
    try:
        result = {
            "race_id": f"{race_date}_{track_code}_{rc_no}",
            "status": "success",
            "error": None,
            "data": {},
        }

        # 경주 데이터 가져오기
        entries = orchestrator.db_helper.get_entries_for_backtest(
            race_date, track_code, rc_no
        )

        if not entries:
            result["status"] = "no_data"
            result["error"] = "No entries found for race"
            return result

        # 각 마필 처리
        processed_horses = []
        for entry in entries:
            hr_no = entry["hr_no"]
            jk_no = entry["jk_no"]
            tr_no = entry["tr_no"]

            # 마필 데이터 빌드
            horse_data = build_horse_data(
                orchestrator.db_helper, hr_no, race_date, track_code, rc_no
            )

            # 피처 추출
            features = orchestrator.feature_extractor.build_race_features(
                hr_no, jk_no, tr_no, race_date
            )

            # 추천 생성
            recommendation = get_recommendation(features, orchestrator.strategy)

            processed_horses.append(
                {
                    "horse_data": horse_data,
                    "features": features,
                    "recommendation": recommendation,
                }
            )

        result["data"]["processed_horses"] = processed_horses
        result["data"]["entry_count"] = len(entries)

        return result

    except Exception as e:
        logger.error(f"Failed to process race {race_date}_{track_code}_{rc_no}: {e}")
        return {
            "race_id": f"{race_date}_{track_code}_{rc_no}",
            "status": "error",
            "error": str(e),
            "data": {},
        }


def run_pipeline(
    orchestrator: Any, target_date: str, track_filter: str = None, dry_run: bool = False
) -> Dict[str, Any]:
    """
    전체 파이프라인 실행

    Args:
        orchestrator: 오케스트레이터 인스턴스
        target_date: 대상 날짜
        track_filter: 트랙 필터
        dry_run: 드라이런 모드

    Returns:
        파이프라인 결과 딕셔너리
    """
    try:
        pipeline_result = {
            "target_date": target_date,
            "track_filter": track_filter,
            "dry_run": dry_run,
            "races_processed": 0,
            "races_successful": 0,
            "races_failed": 0,
            "total_recommendations": 0,
            "total_betting_amount": 0,
            "expected_return": 0.0,
            "detailed_results": [],
        }

        # 경주 목록 가져오기
        races_to_process = []
        if track_filter:
            # 특정 트랙만 처리
            races_to_process = [
                (target_date, track_filter, rc_no) for rc_no in range(1, 13)
            ]  # 최대 12경주
        else:
            # 모든 트랙 처리
            for track_code in ["1", "2", "3"]:  # 서울, 제주, 부산
                races_to_process.extend(
                    [(target_date, track_code, rc_no) for rc_no in range(1, 13)]
                )

        # 진행 상황 출력
        print_progress(
            0, len(races_to_process), prefix="Processing races", suffix="Complete"
        )

        # 각 경주 처리
        for i, (race_date, track_code, rc_no) in enumerate(races_to_process, 1):
            race_result = process_race(
                orchestrator, race_date, track_code, rc_no, dry_run
            )

            pipeline_result["races_processed"] += 1

            if race_result["status"] == "success":
                pipeline_result["races_successful"] += 1

                # 추천 집계
                for horse_data in race_result["data"].get("processed_horses", []):
                    rec = horse_data["recommendation"]
                    pipeline_result["total_recommendations"] += 1
                    pipeline_result["total_betting_amount"] += rec.get(
                        "betting_amount", 0
                    )
                    pipeline_result["expected_return"] += rec.get(
                        "expected_return", 0.0
                    )
            else:
                pipeline_result["races_failed"] += 1

            pipeline_result["detailed_results"].append(
                {
                    "race_id": race_result["race_id"],
                    "status": race_result["status"],
                    "entry_count": race_result["data"].get("entry_count", 0),
                }
            )

            # 진행 상황 업데이트
            print_progress(
                i, len(races_to_process), prefix="Processing races", suffix="Complete"
            )

        print("\n")  # 진행 바 줄바꿈
        logger.info(
            f"Pipeline completed: {pipeline_result['races_successful']}/{pipeline_result['races_processed']} races successful"
        )

        return pipeline_result

    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}")
        return {
            "status": "error",
            "error": str(e),
            "races_processed": 0,
            "races_successful": 0,
            "races_failed": 0,
        }
