import logging
import os
import sys
from pathlib import Path

# 로깅 설정
logger = logging.getLogger(__name__)


def initialize() -> bool:
    """KRA QUAD 프로젝트의 루트 경로를 시스템 경로에 등록합니다.

    모든 실행 파일(Entry Point)의 최상단에서 호출되어 E402 에러를 방지하고
    패키지 참조 무결성을 보장합니다.

    Returns:
        bool: 초기화 성공 여부

    Raises:
        RuntimeError: 프로젝트 루트 디렉토리가 존재하지 않거나 접근할 수 없는 경우
    """
    try:
        # core/bootstrap.py 파일의 상위 폴더인 프로젝트 루트를 계산합니다.
        current_file = Path(__file__).resolve()
        project_root = str(current_file.parent.parent)

        # 프로젝트 루트 디렉토리 존재 및 접근 권한 검증
        if not os.path.exists(project_root):
            error_msg = f"프로젝트 루트 디렉토리가 존재하지 않습니다: {project_root}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)

        if not os.access(project_root, os.R_OK | os.X_OK):
            error_msg = f"프로젝트 루트 디렉토리에 접근할 수 없습니다: {project_root}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)

        # 시스템 경로에 프로젝트 루트 추가 (중복 방지)
        if project_root not in sys.path:
            sys.path.insert(0, project_root)
            logger.debug(f"시스템 경로에 프로젝트 루트 추가: {project_root}")

        # 현재 작업 디렉토리를 루트로 고정하여 경로 일관성 유지
        # [주의] 스레드 안전성 문제로 인해 다중 스레드 환경에서는 주의가 필요함
        try:
            os.chdir(project_root)
            logger.debug(f"작업 디렉토리를 프로젝트 루트로 변경: {project_root}")
        except OSError as e:
            logger.warning(f"작업 디렉토리 변경 실패 (스레드 안전성 문제 가능): {e}")
            # 경로 설정은 성공했으므로 계속 진행

        return True

    except Exception as e:
        logger.error(f"부트스트랩 초기화 실패: {e}")
        raise RuntimeError(f"부트스트랩 초기화 실패: {e}") from e
