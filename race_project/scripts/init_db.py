import os
import sqlite3
import logging

# 로깅 설정
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

def init_database(db_path="db/KRA_QUAD.db"):
    """
    DATABASE_GUIDE.md (v27.0) 사양에 맞춰 SQLite 데이터베이스 및 테이블을 초기화합니다.
    """
    # 1. 디렉토리 생성
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    # 2. DB 연결
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    logger.info(f"데이터베이스 초기화 시작: {db_path}")
    
    try:
        # 3. race_entries 테이블 생성 (v27.0 확장 사양)
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS race_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hr_no TEXT,
            race_date TEXT,
            track_code TEXT,
            rc_no INTEGER,
            chul_no INTEGER,
            weight REAL,
            payload REAL,
            jk_no TEXT,
            tr_no TEXT,
            ord INTEGER,
            win_odds REAL,
            plc_odds REAL,
            elo_rating REAL,
            latent_ability REAL,
            uncertainty REAL,
            early_speed_score REAL,      -- v26.0
            mid_stamina_score REAL,       -- v26.0
            final_sprint_score REAL,      -- v26.0
            elo_uncertainty_interaction REAL, -- v26.1
            payload_weight_interaction REAL, -- v26.1
            pace_congestion_index REAL,   -- v26.1
            rust_optimized_feature_1 REAL,    -- v27.0
            rust_optimized_feature_2 REAL,    -- v27.0
            memory_safety_hash TEXT,         -- v27.0
            extra_json TEXT,
            UNIQUE(race_date, track_code, rc_no, chul_no)
        )''')
        logger.info("race_entries 테이블 생성 완료 (v27.0)")

        # 4. races (Header) 테이블 생성
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS races (
            race_date TEXT, 
            track_code TEXT, 
            rc_no INTEGER,
            distance INTEGER, 
            moisture REAL, 
            track_state TEXT,
            weather TEXT, 
            temp REAL,
            extra_json TEXT,
            PRIMARY KEY (race_date, track_code, rc_no)
        )''')
        logger.info("races 테이블 생성 완료")

        # 5. horse_master 테이블 생성
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS horse_master (
            hr_no TEXT PRIMARY KEY,
            hr_name TEXT, 
            sex TEXT, 
            age INTEGER, 
            origin TEXT,
            extra_json TEXT
        )''')
        logger.info("horse_master 테이블 생성 완료")

        # 6. human_master 테이블 생성
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS human_master (
            p_type TEXT, 
            p_code TEXT, 
            p_name TEXT, 
            extra_json TEXT,
            PRIMARY KEY (p_type, p_code)
        )''')
        logger.info("human_master 테이블 생성 완료")

        # 7. predictions 테이블 생성
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS predictions (
            race_date TEXT, 
            track_code TEXT, 
            rc_no INTEGER,
            chul_no INTEGER, 
            model_version TEXT,
            pred_ord INTEGER, 
            pred_time REAL,
            pred_confidence REAL, 
            extra_json TEXT,
            PRIMARY KEY (race_date, track_code, rc_no, chul_no, model_version)
        )''')
        logger.info("predictions 테이블 생성 완료")

        conn.commit()
        logger.info("모든 테이블 초기화 및 커밋 완료")

    except Exception as e:
        logger.error(f"데이터베이스 초기화 중 오류 발생: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    # 프로젝트 루트 기준으로 실행되도록 경로 설정
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    target_db = os.path.join(project_root, "db", "KRA_QUAD.db")
    init_database(target_db)

