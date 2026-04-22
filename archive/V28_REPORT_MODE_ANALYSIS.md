# V28.0 Report Mode Analysis

## 1) Baseline Report Result

- Command:
  - `python scripts/training/train_ranker.py --mode report --output ranker_model_v28_weighted.pkl`
- Output summary:
  - Total features: 67
  - Non-zero importance features: 3
  - Top importance:
    - `elo_rating`: 1645
    - `payload`: 636
    - `weight`: 387
  - All remaining 64 features currently have zero gain importance in this model artifact.

## 2) Interpretation (Domain Split)

- **Ability domain**
  - Active: `elo_rating`
  - Inactive: `latent_ability`, `uncertainty`, pace-related ability signals
- **Synergy domain**
  - No active feature in current model gain profile
- **Ranking domain**
  - No active feature in current model gain profile
- **Pace domain**
  - No active feature in current model gain profile

This indicates the trained model is functionally dominated by three physical/base signals and is not using most engineered signals despite high headline metrics.

## 3) Baseline Metric Gate (from saved evaluation report)

- Global calibration metrics:
  - `NDCG@4`: 0.8978036979991023
  - `Top-1 Accuracy`: 0.9839119390347163
  - `NDCG@3`: 0.8884417495070145
  - `Precision@4`: 0.8480101608806097
- Distance snapshots:
  - `1200m NDCG@4`: 0.8848098270080051 (stable sample size)
  - `1800m NDCG@4`: 0.8182880907071639 (small sample size)

## 4) Pass/Fail Criteria for Accuracy-Maximizing Iterations

- **Primary (must pass)**
  - `NDCG@4 >= 0.8978`
  - `Top-1 Accuracy >= 0.9839`
- **Secondary (must not regress materially)**
  - `NDCG@3 >= 0.8884`
  - `Precision@4 >= 0.8480`
  - Distance robustness:
    - `1200m NDCG@4` drop <= 0.01
    - `1800m NDCG@4` should not decrease (already weak, protect tail segment)

## 5) Next-Cycle Candidate Queue

### Candidate A (Safe, first run): Rebalance tree capacity
- Intention: encourage usage of non-dominant engineered features without large architecture change.
- Tune set (small delta):
  - `num_leaves`: 31 -> 63
  - `min_child_samples`: 20 -> 10
  - `feature_fraction`: 0.8 -> 0.95
- Expected effect:
  - Increased split diversity; possibility to activate ranking/synergy features.

### Candidate B (Regularization-controlled)
- Intention: reduce over-reliance on 3 dominant features.
- Tune set:
  - `reg_alpha`: 0.1 -> 0.2
  - `reg_lambda`: 0.1 -> 0.3
  - `min_split_gain`: 0.1 -> 0.05
- Expected effect:
  - Better generalization while allowing selective additional splits.

### Candidate C (Prune-ready precheck)
- Intention: prepare for prune mode with guardrails.
- Rule:
  - Keep currently active 3 features fixed.
  - Remove zero-importance features only in small batches (10-15 each run), not all at once.
  - Require full metric gate pass before next batch.

## 6) Risks and Control

- Current report run warns about sklearn version mismatch during model load.
- Control:
  - Pin/align sklearn version between train and report environments before large experiment rounds.
  - Keep this as an environment integrity task (not model logic task).
