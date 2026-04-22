import json
import logging
import gc
from pathlib import Path
from typing import Any, Dict

import matplotlib
# Fix Windows file handle leak: Use non-interactive Agg backend
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from koreanize_matplotlib import koreanize_matplotlib  # v28 Project Standard


# Initialize font handling once at module level
import koreanize_matplotlib
matplotlib.rcParams['axes.unicode_minus'] = False

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path("data/08_reporting")
METRICS_BLACKLIST = {
    "Count", "Races", "feature_importance", "Total_Races", 
    "정배 실패 경주 수", "Baseline_Random_Trio_Rate", 
    "Performance_Ratio_vs_Random", "NDCG_Score_Training"
}


def visualize_results(results: Dict[str, Any]) -> None:
    """
    [v28.0] Visualization node with Korean font support.
    
    Generates performance metrics charts, feature importance plots
    and exports raw results to JSON format.
    """
    if not results:
        logger.warning("Empty results received, skipping visualization")
        return
    
    _ensure_output_directory()
    
    _plot_betting_metrics(results)
    
    if "feature_importance" in results:
        _plot_feature_importance(results["feature_importance"])
    
    _export_results_json(results)


def _ensure_output_directory() -> None:
    """Create output directory if it does not exist."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _plot_betting_metrics(results: Dict[str, Any]) -> None:
    """Generate bar chart for betting performance metrics."""
    metrics = {k: v for k, v in results.items() if k not in METRICS_BLACKLIST}
    
    if not metrics:
        logger.debug("No valid metrics found for plotting")
        return

    names = [
        k.replace(" 입상률 (Top 3)", "")
         .replace(" 적중률", "")
         .replace("방어 효과 (Insurance)", "방어")
        for k in metrics.keys()
    ]
    values = list(metrics.values())
    
    plt.figure(figsize=(12, 6))
    ax = plt.gca()
    
    bars = ax.bar(names, values, color="#1f77b4")
    
    ax.set_title("Betting Simulation Hit Rates", fontsize=14, pad=15)
    ax.set_ylim(0, 1)
    ax.tick_params(axis='x', rotation=45)
    
    # Add value labels on top of bars
    for bar in bars:
        height = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width()/2., height,
            f"{height:.3f}",
            ha='center', va='bottom', fontsize=9
        )
    
    # matplotlib 3.9.0 버그: X축 레이블이 길 경우 tight_layout()이 실패하면서
    # 이후 savefig에서 PNG 파일이 손상되는 문제가 있으므로 제거합니다.
    # savefig의 bbox_inches="tight" 옵션으로 여백을 처리합니다.
    plt.savefig(OUTPUT_DIR / "betting_metrics.png", 
                dpi=120, 
                bbox_inches="tight",
                pad_inches=0.5)
    
    # Complete cleanup to prevent Windows file handle lock
    plt.close('all')
    gc.collect()


def _plot_feature_importance(feature_importance: Dict[str, Any]) -> None:
    """Generate feature importance horizontal bar chart."""
    fi_df = pd.DataFrame(feature_importance).sort_values("Importance", ascending=True)
    
    plt.figure(figsize=(10, 8))
    ax = plt.gca()
    
    y_pos = range(len(fi_df))
    ax.barh(y_pos, fi_df["Importance"], color="#2ca02c")
    
    ax.set_yticks(y_pos)
    ax.set_yticklabels(fi_df["Feature"])
    ax.set_title("Feature Importance in LTR Model", fontsize=14, pad=15)
    ax.set_xlabel("Importance Score")
    
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "feature_importance.png", 
                dpi=120, 
                bbox_inches="tight")
    
    # Complete cleanup to prevent Windows file handle lock
    plt.close('all')
    gc.collect()


def _export_results_json(results: Dict[str, Any]) -> None:
    """Export raw results to JSON file."""
    output_path = OUTPUT_DIR / "betting_simulation.json"
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=4, ensure_ascii=False)
    
    logger.debug(f"Results exported to {output_path}")