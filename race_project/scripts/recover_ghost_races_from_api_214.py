
"""
recover_ghost_races_from_api_214.py  (v4.0 - Dual API Support)
API 214_1 또는 API 4_3을 선택하여 '데이터 구멍'을 복구합니다.
- API 214_1: 헤더(날씨, 주로, 함수율) + 성적 동시 복원 (일일 3,000건 한도)
- API 4_3  : 성적 전용 복원. 더 넓은 커버리지, 별도 할당량 사용 가능
"""

import sys
from pathlib import Path
import argparse
import logging
import sqlite3
import re

sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from core.api_client import KRA_API_Client
from core.utils import clean_float, parse_horse_weight, parse_moisture

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

DB_PATH = Path("c:/Work/RACE/db/KRA_QUAD.db")

# API 214_1: (1:서울, 2:제주, 3:부경)
TRACK_TO_MEET_214 = {"서울": "1", "부산경남": "3", "제주": "2"}
# API 4_3: (1:서울, 2:부경, 3:제주)
TRACK_TO_MEET_4_3 = {"서울": "1", "부산경남": "2", "제주": "3"}


def parse_track_and_moisture(track_str):
    if not track_str:
        return None, 0
    moisture = 0
    match = re.search(r'(\d+)%', track_str)
    if match:
        moisture = int(match.group(1))
    state = track_str.split('(')[0].strip()
    return state, moisture


def recover_via_api214(client, cursor, race_date, track_code, rc_no, execute=False):
    """API 214_1을 사용한 헤더+성적 동시 복구"""
    meet = TRACK_TO_MEET_214.get(track_code)
    if not meet:
        return False

    items = client.get_historical_race_details(meet=meet, date=race_date, rc_no=rc_no)
    if not items:
        return False

    first = items[0]
    raw_track = first.get("track", "")
    track_state, moisture = parse_track_and_moisture(raw_track)
    weather = first.get("weather", "")
    distance = int(clean_float(first.get("rcDist"), 0))

    if execute:
        cursor.execute("""
            UPDATE races 
            SET distance = ?, weather = ?, track_state = ?, moisture = ?,
                extra_json = REPLACE(extra_json, 'header_backfill_candidates', 'header_backfilled_success')
            WHERE race_date = ? AND track_code = ? AND rc_no = ?
        """, (distance, weather, track_state, moisture, race_date, track_code, rc_no))

        cursor.execute("DELETE FROM race_results WHERE race_date=? AND track_code=? AND rc_no=?",
                       (race_date, track_code, rc_no))

        for item in items:
            raw_time = str(item.get("rcTime", "0"))
            try:
                if ":" in raw_time:
                    m, s = map(float, raw_time.split(":"))
                    total_seconds = m * 60 + s
                else:
                    total_seconds = clean_float(raw_time, 0.0)
            except Exception:
                total_seconds = 0.0

            cursor.execute("""
                INSERT INTO race_results (race_date, track_code, rc_no, chul_no, ord, finish_time)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (race_date, track_code, rc_no,
                  item.get("chulNo"),
                  int(clean_float(item.get("ord"), 99)),
                  total_seconds))

    logger.info(f"[214_1] Recovered {race_date} {track_code} {rc_no} ({len(items)} runners). "
                f"Weather:{weather} Track:{track_state}({moisture}%)")
    return True


def recover_via_api4_3(client, cursor, race_date, track_code, rc_no, execute=False, cleanup=False):
    """
    API 4_3을 사용한 통합 데이터 보완 및 복구 (v4.5)
    - 성적, 기상, 주로상태, 함수율, 마체중 동시 보완
    - cleanup=True 일 때 데이터가 없으면 DB 레코드 삭제
    """
    meet = TRACK_TO_MEET_4_3.get(track_code)
    if not meet:
        return False

    safe_date = str(race_date).replace("-", "")
    items = client.get_race_results(meet=meet, date=safe_date, rc_no=str(rc_no))
    
    # [v4.5] 유효 성적 판별 로직 추가 (출전표만 있고 경기가 없었던 경우 식별)
    valid_count = 0
    if items:
        for item in items:
            ord_val = int(clean_float(item.get("ord"), 99))
            # rcTime이 0이 아니거나 순위가 99가 아닌 경우 유효로 간주
            if ord_val < 90 or clean_float(item.get("rcTime"), 0.0) > 0:
                valid_count += 1

    if not items or valid_count == 0:
        if cleanup and execute:
            logger.warning(f"[CLEANUP] No valid results found for {race_date} {track_code} {rc_no} (Valid Count: {valid_count}). Deleting ghost record.")
            cursor.execute("DELETE FROM race_results WHERE race_date=? AND track_code=? AND rc_no=?", (race_date, track_code, rc_no))
            cursor.execute("DELETE FROM race_entries WHERE race_date=? AND track_code=? AND rc_no=?", (race_date, track_code, rc_no))
            cursor.execute("DELETE FROM races WHERE race_date=? AND track_code=? AND rc_no=?", (race_date, track_code, rc_no))
            return True
        return False

    if execute:
        # 1. 헤더 정보 보완 (races 테이블)
        first = items[0]
        weather = first.get("weather", "")
        raw_track = first.get("track", "")
        track_state = raw_track.split('(')[0].strip() if raw_track else ""
        moisture = parse_moisture(raw_track)
        distance = int(clean_float(first.get("rcDist"), 0))

        cursor.execute("""
            UPDATE races 
            SET distance = ?, weather = ?, track_state = ?, moisture = ?
            WHERE race_date = ? AND track_code = ? AND rc_no = ?
        """, (distance, weather, track_state, moisture, race_date, track_code, rc_no))

        # 2. 성적 정보 복구 (race_results 테이블)
        cursor.execute("DELETE FROM race_results WHERE race_date=? AND track_code=? AND rc_no=?",
                       (race_date, track_code, rc_no))

        for item in items:
            raw_time = str(item.get("rcTime", item.get("g3f", "0")))
            try:
                if ":" in raw_time:
                    m, s = map(float, raw_time.split(":"))
                    total_seconds = m * 60 + s
                else:
                    total_seconds = clean_float(raw_time, 0.0)
            except Exception:
                total_seconds = 0.0

            cursor.execute("""
                INSERT INTO race_results (race_date, track_code, rc_no, chul_no, ord, finish_time)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (race_date, track_code, rc_no,
                  item.get("chulNo"),
                  int(clean_float(item.get("ord"), 99)),
                  total_seconds))
            
            # 3. 마체중 보완 (race_entries 테이블)
            raw_wg_hr = item.get("wgHr", "")
            weight, _ = parse_horse_weight(raw_wg_hr)
            if weight > 0:
                cursor.execute("""
                    UPDATE race_entries
                    SET weight = ?
                    WHERE race_date = ? AND track_code = ? AND rc_no = ? AND chul_no = ?
                """, (weight, race_date, track_code, rc_no, item.get("chulNo")))

    logger.info(f"[API4_3] Supplemented {race_date} {track_code} {rc_no} ({len(items)} runners). "
                f"Weather: {items[0].get('weather')} Track: {items[0].get('track')}")
    return True


def main():
    parser = argparse.ArgumentParser(description="KRA Ghost Race Recovery Tool v4.0")
    parser.add_argument("--execute", action="store_true", help="Apply changes to DB")
    parser.add_argument("--limit", type=int, default=100, help="Max races to process")
    parser.add_argument("--order", type=str, choices=["ASC", "DESC"], default="DESC")
    parser.add_argument("--max-fail", type=int, default=50)
    parser.add_argument("--start-date", type=str, help="YYYYMMDD")
    parser.add_argument("--end-date", type=str, help="YYYYMMDD")
    parser.add_argument("--mode", type=str, choices=["ghost", "all-missing", "incomplete"], default="ghost")
    parser.add_argument("--cleanup", action="store_true", help="Delete races with 0 results in API")
    parser.add_argument("--api", type=str, choices=["214", "4_3", "auto"], default="214",
                        help="214: API214_1(헤더+성적), 4_3: API4_3(통합보완), auto: 214 먼저 시도 후 4_3 fallback")
    args = parser.parse_args()

    client = KRA_API_Client()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    if args.mode == "ghost":
        query = "SELECT race_date, track_code, rc_no FROM races WHERE extra_json LIKE '%header_backfill_candidates%'"
    elif args.mode == "incomplete":
        query = """
            SELECT r.race_date, r.track_code, r.rc_no FROM races r
            WHERE (r.moisture IS NULL OR r.weather IS NULL)
               OR EXISTS (SELECT 1 FROM race_results rr 
                          WHERE rr.race_date=r.race_date AND rr.track_code=r.track_code 
                            AND rr.rc_no=r.rc_no AND rr.finish_time IS NULL)
        """
    else:
        query = """
            SELECT r.race_date, r.track_code, r.rc_no FROM races r
            WHERE (SELECT count(*) FROM race_results rr 
                   WHERE rr.race_date=r.race_date AND rr.track_code=r.track_code 
                     AND rr.rc_no=r.rc_no AND rr.finish_time > 0) = 0
              AND (SELECT count(*) FROM race_entries re 
                   WHERE re.race_date=r.race_date AND re.track_code=r.track_code AND re.rc_no=r.rc_no) > 0
        """

    params = []
    date_prefix = "r.race_date" if args.mode in ["all-missing", "incomplete"] else "race_date"
    if args.start_date:
        query += f" AND {date_prefix} >= ?"
        params.append(args.start_date)
    if args.end_date:
        query += f" AND {date_prefix} <= ?"
        params.append(args.end_date)

    query += f" ORDER BY race_date {args.order}, rc_no {args.order} LIMIT ?"
    params.append(args.limit)

    cursor.execute(query, params)
    targets = cursor.fetchall()

    logger.info(f"Mode: {args.mode.upper()} | API: {args.api.upper()} | "
                f"Targets: {len(targets)} | {'EXECUTE' if args.execute else 'DRY-RUN'} ({args.order})")

    success_count = 0
    fail_streak = 0

    try:
        for race_date, track_code, rc_no in targets:
            success = False

            if args.api == "214":
                success = recover_via_api214(client, cursor, race_date, track_code, rc_no, args.execute)
            elif args.api == "4_3":
                success = recover_via_api4_3(client, cursor, race_date, track_code, rc_no, args.execute, cleanup=args.cleanup)
            elif args.api == "auto":
                # 214 먼저 시도, 실패하면 4_3으로 자동 전환
                success = recover_via_api214(client, cursor, race_date, track_code, rc_no, args.execute)
                if not success:
                    success = recover_via_api4_3(client, cursor, race_date, track_code, rc_no, args.execute, cleanup=args.cleanup)
                    if success:
                        logger.info(f"  -> Fallback to API4_3 succeeded.")

            if success:
                success_count += 1
                fail_streak = 0
                if args.execute:
                    conn.commit()
            else:
                fail_streak += 1
                logger.warning(f"Failed: {race_date} {track_code} {rc_no}. Streak: {fail_streak}")

            if fail_streak >= args.max_fail:
                logger.error(f"Stopped after {args.max_fail} consecutive failures.")
                break

    except KeyboardInterrupt:
        logger.info("Interrupted by user.")
    finally:
        conn.close()

    logger.info(f"Done. Success: {success_count} / Targets: {len(targets)}")


if __name__ == "__main__":
    main()
