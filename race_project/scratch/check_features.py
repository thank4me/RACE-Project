import pandas as pd
import numpy as np

try:
    path = r"C:\Work\RACE\race_project\data\03_primary\preprocessed_data.parquet"
    df = pd.read_parquet(path)
    
    feature_cols = [
        "elo_rating", "latent_ability", "uncertainty", 
        "early_speed_score", "mid_stamina_score", "final_sprint_score",
        "elo_uncertainty_interaction", "payload_weight_interaction", "pace_congestion_index",
        "competitiveness_index", "physical_score", "synergy_effect_score",
        "wgHr", "wgBudam", "rcDist", "gate_position_advantage"
    ]
    
    available_cols = [c for c in feature_cols if c in df.columns]
    
    print("Column Statistics:")
    stats = []
    for col in available_cols:
        col_data = df[col]
        stats.append({
            "feature": col,
            "mean": col_data.mean(),
            "std": col_data.std(),
            "unique": col_data.nunique(),
            "nulls": col_data.isna().sum(),
            "min": col_data.min(),
            "max": col_data.max()
        })
    
    stats_df = pd.DataFrame(stats)
    print(stats_df.to_string())
    
    print("\nSample Data (first 5 rows):")
    print(df[available_cols].head())

except Exception as e:
    print(f"Error: {e}")
