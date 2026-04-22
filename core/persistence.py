import json
import os
from typing import Any, Dict, List, Optional, Union, cast


class PersistenceManager:
    """
    [v20.3] Decoupled Persistence Manager.
    Uses Dependency Injection for configuration paths.
    """

    def __init__(
        self,
        base_path: str,
        archive_dir: str,
        stages: List[str],
        track_mapping: Dict[str, str],
    ):
        self.base_path = base_path
        self.archive_dir = archive_dir
        self.stages = stages
        self.track_mapping = track_mapping
        self._ensure_dirs()

    def _ensure_dirs(self) -> None:
        """필요한 데이터 디렉토리가 존재하는지 확인하고 생성함."""
        for stage in self.stages:
            path = os.path.join(self.base_path, stage)
            os.makedirs(path, exist_ok=True)

    def infer_track_code(
        self, date: str, race_id: str, stage: str = "ingest"
    ) -> Optional[str]:
        """[KISS] 파일 시스템에서 해당 일자/경주의 트랙 정보를 유추함."""
        stage_dir = os.path.join(self.base_path, stage)
        if not os.path.isdir(stage_dir):
            return None

        search_prefix = f"{date}_"
        search_suffix = f"_r{race_id}"
        
        # [v21.7] 하위 디렉토리까지 포함하여 트랙 코드 검색
        for _, _, files in os.walk(stage_dir):
            for fname in files:
                if not fname.startswith(search_prefix):
                    continue
                for code in self.track_mapping:
                    if fname.startswith(f"{search_prefix}{code}{search_suffix}"):
                        return code
        return None

    def _get_filename(
        self, stage: str, date: str, race_id: str, track: Optional[str] = None
    ) -> str:
        """[KISS] 일관된 파일명 규칙 생성."""
        track_code = track if track is not None else self.infer_track_code(date, race_id, stage)
        
        if track_code and track_code in self.track_mapping:
            track_code = self.track_mapping[track_code]
        
        if track_code:
            track_code = track_code.strip("_")
            return f"{date}_{track_code}_r{race_id}_{stage}.json"
        
        return f"{date}_r{race_id}_{stage}.json"

    def save_stage_data(
        self,
        stage: str,
        date: str,
        race_id: str,
        data: Union[Dict[str, Any], List[Any]],
        track: Optional[str] = None,
    ) -> str:
        """특정 스테이지의 데이터를 JSON 파일로 저장함."""
        if stage not in self.stages:
            raise ValueError(f"Invalid stage: {stage}")

        # [v21.7] 연/월 단위 계층형 디렉토리 생성 (data/stage/YYYY/MM/)
        sub_dir = os.path.join(self.base_path, stage)
        if len(date) >= 6 and date.isdigit():
            sub_dir = os.path.join(sub_dir, date[:4], date[4:6])
        
        os.makedirs(sub_dir, exist_ok=True)
        filename = self._get_filename(stage, date, race_id, track)
        file_path = os.path.join(sub_dir, filename)

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            return file_path
        except (OSError, json.JSONDecodeError) as e:
            raise ValueError(f"Failed to save stage data to {file_path}: {str(e)}") from e

    def _load_json_file(self, path: str) -> Optional[Dict[str, Any]]:
        """단일 JSON 파일을 안전하게 로드하는 헬퍼."""
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
                return cast(Dict[str, Any], data)
        except FileNotFoundError:
            return None
        except (OSError, json.JSONDecodeError) as e:
            raise ValueError(f"Corrupted or unreadable file: {path}") from e

    def load_stage_data(
        self, stage: str, date: str, race_id: str, track: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """특정 스테이지의 데이터를 로드함 (기본 경로 및 아카이브 경로 자동 탐색)."""
        if stage not in self.stages:
            raise ValueError(f"Invalid stage: {stage}")
            
        filename = self._get_filename(stage, date, race_id, track)

        # 1. 계층형 경로 우선 탐색
        if len(date) >= 6 and date.isdigit():
            sub_path = os.path.join(date[:4], date[4:6])
            primary_path = os.path.join(self.base_path, stage, sub_path, filename)
            
            result = self._load_json_file(primary_path)
            if result is not None:
                return result

        # 2. 레거시 경로 탐색
        legacy_path = os.path.join(self.base_path, stage, filename)
        result = self._load_json_file(legacy_path)
        if result is not None:
            return result

        # 3. 아카이브 경로 탐색
        archive_path = os.path.join(self.archive_dir, date, filename)
        return self._load_json_file(archive_path)

    def get_available_dates(self) -> List[str]:
        """
        [v20.3] 분석 가능한 데이터가 존재하는 모든 날짜 목록을 스캔함.
        아카이브 및 로컬 스테이지 디렉토리를 모두 포함.
        """
        dates = set()

        try:
            if os.path.exists(self.archive_dir):
                dates.update(
                    [
                        d
                        for d in os.listdir(self.archive_dir)
                        if os.path.isdir(os.path.join(self.archive_dir, d))
                    ]
                )
        except Exception as e:
            raise ValueError(f"Failed to scan archive directory: {e}")

        # 현재 data 폴더 내의 파일들에서 날짜 추출 (8자리 숫자 패턴)
        try:
            for _, _, files in os.walk(self.base_path):
                for f in files:
                    if len(f) >= 8 and f[:8].isdigit():
                        dates.add(f[:8])
        except Exception as e:
            raise ValueError(f"Failed to scan base directory: {e}")

        return sorted(list(dates), reverse=True)
