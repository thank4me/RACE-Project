# Orchestrator 모듈 통합
import importlib.util
import os
import sys

# 메인 orchestrator.py 모듈에서 KRAOrchestrator 클래스 가져오기
current_dir = os.path.dirname(__file__)
parent_dir = os.path.dirname(current_dir)
orchestrator_file = os.path.join(parent_dir, "orchestrator.py")

# 직접 파일로부터 모듈 로드
spec = importlib.util.spec_from_file_location("orchestrator_main", orchestrator_file)
orchestrator_main = importlib.util.module_from_spec(spec)
sys.modules["orchestrator_main"] = orchestrator_main
spec.loader.exec_module(orchestrator_main)

KRAOrchestrator = orchestrator_main.KRAOrchestrator

from .monitor import Monitor
from .pipeline import (
    build_horse_data,
    get_recommendation,
    print_progress,
    process_race,
    run_pipeline,
)
from .reporting import (
    generate_race_detail_md,
    get_recent_logs,
    send_email_report,
    write_integrated_report,
)
from .scheduler import Scheduler
from .task_queue import TaskQueue

__all__ = [
    "KRAOrchestrator",
    "Scheduler",
    "TaskQueue",
    "Monitor",
    # Reporting functions
    "get_recent_logs",
    "send_email_report",
    "write_integrated_report",
    "generate_race_detail_md",
    # Pipeline functions
    "print_progress",
    "build_horse_data",
    "get_recommendation",
    "process_race",
    "run_pipeline",
]
