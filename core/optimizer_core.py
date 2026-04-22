import inspect
import json
import os
import shutil
from datetime import datetime
from typing import Any, Dict, List, Tuple, MutableMapping, cast

import optuna

from core import config


class KRAQuantOptimizerCore:
    """
    [v22.0] 통합 분석 엔진 최적화 코어
    모든 트랙(S/B/J)의 물리, 전략, 가중치 파라미터를 통합 관리하고 최적화합니다.
    """

    # 클래스 상수
    MEET_MAP: Dict[str, str] = {"S": "1", "J": "2", "B": "3"}
    TRACK_FILENAMES: Dict[str, str] = {"S": "seoul.json", "B": "busan.json", "J": "jeju.json"}
    
    def __init__(self, track_code: str, backtester_class: Any):
        self.track_code = track_code
        self.target_meet = self.MEET_MAP.get(track_code, "1")
        
        # 클래스이면 인스턴스화, 이미 인스턴스이면 그대로 사용
        self.backtester = (
            backtester_class()
            if inspect.isclass(backtester_class)
            else backtester_class
        )

        # 프로젝트 루트 경로 확보 (bootstrap을 통해 이미 설정된 sys.path 활용)
        self.project_root = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..")
        )

    def get_search_space(self, trial: optuna.Trial) -> Dict[str, Any]:
        """최신 v21.x 엔진 사양에 맞춘 전체 탐색 공간 정의"""
        try:
            space = {
                # 1. 원천 로직 파라미터 (Scoring Logic)
                "logic": {
                    "dry_heavy_limit": trial.suggest_float(
                        "dry_heavy_limit", -35.0, -10.0, step=0.1
                    ),
                    "wet_heavy_bonus": trial.suggest_float(
                        "wet_heavy_bonus", 5.0, 25.0, step=0.1
                    ),
                    "efficiency_limit": trial.suggest_float(
                        "efficiency_limit", -40.0, -10.0, step=0.1
                    ),
                    "jockey_synergy": trial.suggest_float(
                        "jockey_synergy", 2.0, 15.0, step=0.1
                    ),
                    "h2h_unit": trial.suggest_float("h2h_unit", 1.0, 6.0, step=0.1),
                    "fighting_limit_up": trial.suggest_float(
                        "fighting_limit_up", -35.0, -10.0, step=0.1
                    ),
                },
                # 2. 물리 팩터 (Physics)
                "physics": {
                    "efficiency_threshold": trial.suggest_float(
                        "efficiency_threshold", 0.08, 0.35, step=0.01
                    ),
                    "dist_decay_factor": trial.suggest_float(
                        "dist_decay_factor", -0.01, 0.02, step=0.001
                    ),
                    "wind_impact_coefficient": trial.suggest_float(
                        "wind_impact_coefficient", 0.0, 0.2, step=0.01
                    ),
                },
                # 3. 전략 파라미터 (Strategy)
                "strategy": {
                    "pace": {
                        "front_runner_s1f_threshold": trial.suggest_float(
                            "front_runner_s1f", 12.0, 15.5, step=0.1
                        ),
                        "pace_pressure_penalty": trial.suggest_float(
                            "pace_penalty", -8.0, 0.0, step=0.1
                        ),
                    },
                    "rest": {
                        "long_rest_penalty": trial.suggest_float(
                            "long_rest", -30.0, 0.0, step=0.1
                        ),
                        "short_rest_penalty": trial.suggest_float(
                            "short_rest", -10.0, 5.0, step=0.1
                        ),
                    },
                },
                # 4. 카테고리별 가중치 (Weights)
                "weights": {
                    "physical_dynamic": trial.suggest_float(
                        "w_phys", 0.10, 0.90, step=0.01
                    ),
                    "recent_performance": trial.suggest_float(
                        "w_perf", 0.05, 0.60, step=0.01
                    ),
                    "rating_power": trial.suggest_float(
                        "w_rating", 0.0, 0.50, step=0.01
                    ),
                    "last_record": trial.suggest_float(
                        "w_record", 0.0, 0.50, step=0.01
                    ),
                },
            }

            # 제주 트랙 전용 물리 체급 설정
            if self.track_code == "J":
                physics = cast(Dict[str, Any], space["physics"])
                physics["jeju_small_max"] = trial.suggest_float(
                    "jeju_small_max", 250.0, 320.0, step=1.0
                )
                physics["jeju_large_min"] = trial.suggest_float(
                    "jeju_large_min", 310.0, 400.0, step=1.0
                )

            return space
        except Exception as e:
            raise ValueError(f"Failed to get search space: {e}")

    def inject_to_config(self, space: Dict[str, Any]) -> None:
        """탐색된 파라미터를 엔진 런타임 설정에 실시간 주입"""
        tc = self.track_code
        
        # 공통 설정 업데이트 헬퍼
        def update_config(container: MutableMapping, key: str, values: Dict[str, Any]) -> None:
            if tc not in container:
                container[tc] = {}
            container[tc].update(values)
        
        try:
            # 1. 로직 및 전역 가산점
            update_config(config.CORE_QUANT_STRATEGY, tc, space["logic"])

            # 2. 물리 설정
            config.EFFICIENCY_RATIO_CONFIG[tc] = space["physics"]["efficiency_threshold"]
            phys_cfg = config.TRACK_PHYSICAL_CONFIG
            if tc not in phys_cfg:
                phys_cfg[tc] = {}
            phys_cfg[tc]["dist_decay_factor"] = space["physics"]["dist_decay_factor"]

            # 3. 전략 설정
            update_config(config.PACE_ANALYSIS_CONFIG, tc, space["strategy"]["pace"])

            # 4. 가중치 설정
            update_config(config.SCORING_WEIGHTS, tc, space["weights"])
        except Exception as e:
            raise ValueError(f"Failed to inject to config: {e}") from e

    def run_cv_backtest(self, cv_splits: List[Tuple[str, str, float]]) -> float:
        """교차 검증을 통한 가중 평균 스코어 산출"""
        scores, weights = [], []
        for start, end, weight in cv_splits:
            metrics = self.backtester.batch_run(
                start, end, meet=self.target_meet, silent=True
            )
            scores.append(float(metrics.get("score", 0.0)))
            weights.append(weight)

        total_weight = sum(weights)
        if not weights or total_weight == 0:
            return 0.0
        return sum(s * w for s, w in zip(scores, weights)) / total_weight

    def save_to_json(self, best_params: Dict[str, Any]) -> None:
        """최적화된 결과를 해당 트랙의 JSON 파일에 영구 저장"""
        path = os.path.join(
            self.project_root, "configs", "tracks", self.TRACK_FILENAMES[self.track_code]
        )

        try:
            if os.path.exists(path):
                shutil.copy2(path, f"{path}.bak")

            with open(path, encoding="utf-8") as f:
                spec = json.load(f)

            # 1. Scoring Logic & Weights
            logic_params = [
                "dry_heavy_limit", "wet_heavy_bonus", "efficiency_limit",
                "jockey_synergy", "h2h_unit", "fighting_limit_up"
            ]
            spec["scoring"]["logic"].update({
                k: round(best_params[k], 2)
                for k in logic_params
                if k in best_params
            })

            spec["scoring"].setdefault("weights", {})
            spec["scoring"]["weights"].update({
                "physical_dynamic": round(best_params.get("w_phys", 0.40), 2),
                "recent_performance": round(best_params.get("w_perf", 0.25), 2),
                "rating_power": round(best_params.get("w_rating", 0.20), 2),
                "last_record": round(best_params.get("w_record", 0.20), 2),
            })

            # 2. Physics & Strategy
            spec["physics"]["efficiency_threshold"] = round(
                best_params.get("efficiency_threshold", 0.12), 2
            )
            spec["physics"]["physical_rules"]["dist_decay_factor"] = round(
                best_params.get("dist_decay_factor", 0.0), 4
            )

            # 3. Strategy Parameters
            strategy_params = spec.setdefault("strategy_params", {})
            
            # Pace Analysis Mapping
            pace_cfg = strategy_params.setdefault("pace_analysis", {})
            if "front_runner_s1f" in best_params:
                pace_cfg["front_runner_s1f_threshold"] = round(best_params["front_runner_s1f"], 2)
            if "pace_penalty" in best_params:
                pace_cfg["pace_pressure_penalty_per_horse"] = round(best_params["pace_penalty"], 2)

            # Rest Analysis Mapping
            rest_cfg = strategy_params.setdefault("rest_analysis", {})
            if "long_rest" in best_params:
                rest_cfg["long_rest_penalty"] = round(best_params["long_rest"], 2)
            if "short_rest" in best_params:
                rest_cfg["short_rest_penalty"] = round(best_params["short_rest"], 2)

            spec["last_optimized"] = datetime.now().strftime("%Y-%m-%d")

            with open(path, "w", encoding="utf-8") as f:
                json.dump(spec, f, ensure_ascii=False, indent=4)
            print(f"✅ Optimized parameters saved to {path}")
        except Exception as e:
            raise ValueError(f"Failed to save to JSON: {e}") from e
