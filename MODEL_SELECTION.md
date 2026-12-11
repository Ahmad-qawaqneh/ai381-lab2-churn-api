# Churn model selection

MLflow batch `d662a3b-20261211164842` used the same stratified 80/20 split of `churn_v2.csv` for all three candidates.

Logistic regression with C=0.5 gives a regularized linear baseline. The random forest uses 150 depth-6 trees to test nonlinear interactions with bounded tree depth. Gradient boosting uses 120 trees and a learning rate of 0.05 to test sequential fitting with smaller updates.

| Candidate | MLflow run | F1 | AUC | p95 (ms) | Model size (KB) |
| --- | --- | ---: | ---: | ---: | ---: |
| logreg | `5ed631ffa6854f49995c8671f78de549` | 0.5732 | 0.7926 | 13.87 | 3.5 |
| random_forest | `30305fc3012649618164fc9e0ced36bb` | 0.5207 | 0.7499 | 44.16 | 1185.1 |
| gradient_boosting | `e157b6cc03994736b54e27c79fd95e4d` | 0.5311 | 0.7500 | 14.82 | 167.3 |

## F1 by contract

| Candidate | month-to-month | one-year | two-year |
| --- | ---: | ---: | ---: |
| logreg | 0.6277 | 0.4000 | 0.1667 |
| random_forest | 0.5793 | 0.2667 | 0.0000 |
| gradient_boosting | 0.5793 | 0.3810 | 0.1818 |

Logistic regression had the highest overall F1 among candidates within the 20 ms model inference budget. The random forest exceeded that budget in this run. The gate requires at least 0.01 absolute F1 improvement to replace the champion. Latency is for one-row inference on the Windows development machine and may differ on other systems.
