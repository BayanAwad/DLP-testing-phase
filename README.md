# Detecting Data Leakage in Cloud Storage with Interpretable Machine Learning

Semester Project 2026–2027, Syrian Private University, Faculty of AI Engineering.

A leakage-safe reproduction and improvement of Harahap & Hasibuan (2025), *Detecting Data Leakage in Cloud Storage Using Decision Tree Classification*. The code is a port of the Junior Project notebook (`leakage_detection_combined.ipynb`) into tested `src/` modules and reproduces its results exactly. See `CLAUDE.md` for the full design and rules.

To rebuild everything on another PC (for example with Claude Code), start from [REBUILD.md](REBUILD.md).

## Setup

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Download the [Data Leakage Detection](https://www.kaggle.com/datasets/syedmarslanalvi/data-leakage-detection) CSV from Kaggle and save it as `data/raw/Data_Leakage_Detection.csv`.

## Run

```bash
.venv\Scripts\python -m src.train     # about 1 minute; writes reports/ and models/
.venv\Scripts\python -m pytest        # leakage-safety, ceiling and reproduction tests
```

## Results (test set, 9,900 events, opened once)

| Model | PR-AUC | Recall | Precision | Accuracy | MCC | Alert rate |
|---|---|---|---|---|---|---|
| Majority (always normal) | 0.311 | 0.000 | 0.000 | 0.689 | 0.000 | 0% |
| Reference tree (article, leakage-safe) | 0.452 | 0.101 | 0.550 | 0.695 | 0.127 | 6% |
| **Final tree (θ* = 0.416)** | **0.609** | **0.827** | 0.507 | 0.696 | **0.429** | 51% |

**Ceiling:** no model can exceed accuracy **0.743** with the article's nine attributes, or **0.779** with External Destination, because 85–91% of events share their exact attributes with events of the other label.

**What this means:** the final tree catches eight times more leakage than the reference tree, but its accuracy barely moves and about half of all events raise an alert. **The attributes, not the algorithm, limit detection.** Adding External Destination and hour of day gains +0.12 PR-AUC, ensembles gain only +0.01, and resampling does not beat class weights.

**Imbalance handling** (cross-validated, selected tree): class weights stay best on PR-AUC (0.620). SMOTENC (0.611), SMOTEN (0.601) and SMOTE+ENN (0.587) synthesise or remove events in data where most combinations already carry both labels, which adds noise, not information.

**Evasion test** (the 3,079 true-leakage test events, re-scored after an attacker changes attributes they control to the least suspicious allowed value; leaving an event unchanged is always allowed):

| Attack | Recall after | Drop |
|---|---|---|
| none | 0.827 | |
| change login method (pwd / PIN / MFA) | 0.781 / 0.784 / 0.812 | ≤ 0.05 |
| change File Operation | 0.742 | 0.08 |
| change External Destination (either value) | 0.560 | 0.27 |
| **change hour of day** | **0.427** | **0.40** |
| best single change: login, operation or hour | 0.358 | 0.47 |
| best single change, including destination | 0.249 | 0.58 |
| scenario: act in working hours (09:00–17:59) | 0.429 | 0.40 |
| scenario: send to an internal destination | 0.653 | 0.17 |
| **scenario: working hours + internal destination** | **0.197** | **0.63** |

The learned rules lean heavily on *when* and *where*. An insider who exfiltrates during working hours evades about half of the alerts. If they also stage the files on an internal destination first, only one leak in five is still caught. `hour` and External Destination are the attributes that improve detection most on this data, and also the easiest to game. A deployment would need behavioural attributes that are harder to fake, such as per-user history.

"Change External Destination" is stronger than "send to internal" because a few tree paths score *internal* events higher than external ones, and the single-attribute attack picks whichever value lowers the score.

## Prototype service

```bash
.venv\Scripts\python -m service.replay                   # replays the 9,900 test events through the API
.venv\Scripts\python -m streamlit run service/dashboard.py
.venv\Scripts\python -m uvicorn service.api:app --port 8000   # standalone API (POST /score, GET /health)
```

The replay sends each held-out test event as JSON through the same scoring path. Median end-to-end latency is about 6 ms (p95 about 9 ms). Events with a missing or unknown value (10.2% of the test set) come back as `review` with no score, never a guess. Every decision is logged to `reports/service/score_log.jsonl`, and alerts plus review items also go to a SIEM-style sink, `reports/service/alerts.jsonl`. The dashboard shows the score distribution, alert rate by hour and along the stream, latency, and the rule that fired for each alert. Analyst verdicts are stored in `reports/service/verdicts.csv` for retraining.

## Layout

| Path | Contents |
|---|---|
| `src/data.py` | loading, schema check, `hour` feature, audit, split, CV |
| `src/ceiling.py` | Algorithm 1: Acc*, mixed share c, ranked combinations, ceiling PR curve |
| `src/pipeline.py` | encoders, balancers, model factory (everything fitted lives in a Pipeline) |
| `src/threshold.py` | θ selection from out-of-fold training scores |
| `src/evaluate.py` | metrics |
| `src/explain.py` | IF-THEN rules from the tree, permutation importance |
| `src/evasion.py` | robustness test: one attacker-controlled change per leakage event |
| `src/train.py` | Algorithm 2 end to end (CLI) |
| `src/score.py` | Algorithm 3: feature mapper and scorer (`review` for unmappable events) |
| `service/` | `api.py` (FastAPI), `replay.py` (JSON stream), `dashboard.py` (Streamlit) |
| `reports/metrics/` | result tables and `run_info.json` |
| `reports/figures/` | figures |
| `reports/notebook_reference/` | the notebook's original results, used by the reproduction test |
| `tests/` | `test_no_leakage.py` (Rule A), `test_ceiling.py`, `test_reproduces_notebook.py`, `test_api.py` |

Figures in `reports/figures/`: `pr_vs_ceiling.png` (test PR curves against the best achievable curve), `threshold_sweep.png`, `test_evaluation.png` (confusion matrix + PR), `permutation_importance.png`, `final_tree_top.png`, `leakage_by_hour.png`.
