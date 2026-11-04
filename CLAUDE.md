# CLAUDE.md

Context and rules for building this project in Claude Code. Read this fully before writing code. If anything here conflicts with a default assumption you'd otherwise make, **this file wins**.

---

## 1. What this project is

**Title:** Detecting Data Leakage in Cloud Storage with Interpretable Machine Learning
**Course:** Semester Project 2026–2027 — Syrian Private University, Faculty of AI Engineering

**Goal:** Classify individual cloud-storage activity events as `normal` or `leakage` so that (1) a high share of real leakage is detected, (2) false alarms stay manageable, (3) decisions are explainable to a human analyst, and (4) the reported performance is **free of methodological (evaluation) leakage** — i.e. it reflects how the model would behave on genuinely unseen events.

**Baseline we improve on:** Harahap & Hasibuan (2025), *Detecting Data Leakage in Cloud Storage Using Decision Tree Classification*. They trained a tuned CART tree and reached ~0.708 accuracy and only **0.315 recall** on the leakage class — barely above a majority-class predictor (0.690 accuracy), missing ~2/3 of leaks. Their reported confusion matrix: TN=8310, FP=1081, FN=2885, TP=1329.

**The core tension:** The dataset's attributes are *coarse*, so there is a hard **performance ceiling** (duplicate events carry conflicting labels). An honest project measures that ceiling before training and reports every result relative to it. If the ceiling is low, the correct conclusion is "the attributes, not the algorithm, limit detection" — do not chase inflated numbers.

---

## 2. Two rules that must never be broken

These are the heart of the project. Violating them produces results that look good and are wrong.

### Rule A — No methodological (evaluation) leakage
- Split the data **before fitting anything**. The test set (20%, stratified) is locked away and touched **exactly once**, at the very end.
- Every data-dependent step (encoding, imputation, scaling, **resampling/SMOTE**, feature selection) must live **inside an sklearn `Pipeline`** (or `imblearn.pipeline.Pipeline` for resamplers) so it is refit on each training fold only.
- **Never** fit a transformer or run SMOTE on the full dataset before the split. SMOTE/undersampling before the split = synthesis leakage.
- Choose hyper-parameters and the decision threshold on **cross-validation / out-of-fold scores only**, never on the test set.
- Tune on a leakage-relevant score (leakage-class **PR-AUC**, F1, or recall), **never plain accuracy**.

### Rule B — Ceiling first
- Before training any model, compute the Bayes-optimal accuracy `Acc*` and the share `c` of events whose exact attribute combination appears with **both** labels (Algorithm 1 below).
- Report `Acc*`, `c`, and the best achievable PR curve. All model results are reported **relative to this ceiling** and to the trivial majority-class baseline.

---

## 3. The dataset

Public Kaggle dataset ([Data Leakage Detection](https://www.kaggle.com/datasets/syedmarslanalvi/data-leakage-detection)), file `data/raw/Data_Leakage_Detection.csv`: **49,500 events**, 15 columns. Class balance **68.9% normal / 31.1% leakage** (34,105 / 15,395; synthetic data). The majority baseline is therefore **0.689**, matching the article.

**Verified schema** (inspected 2026-11-04). The code uses the CSV headers as-is; `src/data.py` keeps a `CANONICAL` map to the names used in the article/design docs.

| CSV column | Canonical | Type | Values | Notes |
|---|---|---|---|---|
| `Authority` | `Authority` | categorical | staff, manager, senior manager, intern, lead technician | text, not codes |
| `Through_pwd` | | binary | 0.0/1.0 | authenticated via password |
| `Through_pin` | | binary | 0.0/1.0 | authenticated via PIN |
| `Through_MFA` | | binary | 0.0/1.0 | authenticated via MFA |
| `Data Modification` | `Data_Modification` | binary | 0.0/1.0 | |
| `Confidential Data Access` | `Confidential_Data_Access` | binary | 0.0/1.0 | |
| `Confidential File Transfer` | `Confidential_File_Transfer` | binary | 0.0/1.0 | |
| `External Destination` | `External_Destination` | categorical | internal, external | **not used by the article**; strong signal |
| `File Operation` | `Operation` | categorical | move, read, delete, write | |
| `Data Sensitivity Level` | `Data_Sensitivity` | categorical | low, medium, high | |
| `date` | → `hour` | derived | 0–23 | two text formats (`%m/%d/%Y %H:%M`, `%m-%d-%y %H:%M`); only the hour is used |
| `Abnormality` | `Label` | target | 0 = normal, 1 = leakage | **leakage is the positive class** |
| `id`, `user`, `pc` | — | identifiers | | **never used as features** (identity would leak across the split) |

**Missing values:** about 1% blank in every attribute column (353–500 each), so only ~90.7% of rows are complete. Imputation happens **inside the pipeline**, after the split. The ceiling treats a missing value as its own category.

**Combinatorics that drive the ceiling:** with the article's nine attributes there are 4,689 observed combinations (6,737 with External Destination), and 85–91% of events share their combination with events of the other label ⇒ no model can exceed `Acc*` (0.743 for nine attributes, 0.779 with External Destination; optimistic because rare combinations count as correct).

> First task of any data-loading code is still to print the shape, columns, dtypes, value counts and label balance (`src.data.audit`) and check them against this table.

**Encoding note:** these are categorical/binary. Prefer one-hot (or leave trees on integer codes — CART in sklearn handles them, and min-max scaling does not change a tree's splits). Do **not** let SMOTE interpolate raw categoricals into impossible values like `Through_pin = 0.37`; use `SMOTENC` / `SMOTEN` for categorical-aware oversampling.

---

## 4. Build plan (the 8 objectives → modules)

Build in this order. Each step should be runnable and produce an artifact (a metric, a table, a figure) before moving on.

1. **Reproduce the baseline** — CART tree (`DecisionTreeClassifier`, entropy, `max_depth=3`) on the same data; confirm you land near accuracy 0.708 / recall 0.315. This validates your data loading.
2. **Measure the ceiling** — Algorithm 1. Output `Acc*`, `c`, and the combination table ranked by leakage rate.
3. **Leakage-safe pipeline** — encoder + (optional) imbalance handler + classifier, all inside a `Pipeline`. Fit on training folds only.
4. **Handle imbalance** — compare: none, `class_weight='balanced'`, `SMOTENC`, `SMOTE+ENN` — each inside the pipeline, resampled per fold.
5. **Compare models** — Decision Tree, Random Forest, XGBoost under identical CV conditions. Prefer the Decision Tree when it scores within a tolerance `ε` of the best (interpretability tie-break).
6. **Metrics** — leakage-class recall, precision, F1, **PR-AUC**, **MCC**, balanced accuracy. Report every number against the majority baseline, the reference tree, and `Acc*`.
7. **Explainability** — extract IF-THEN rules from the tree (every root→leaf path); permutation importance for all models.
8. **Prototype service** — scoring API + alert dashboard replaying held-out test events as JSON (Section 6).

---

## 5. The three algorithms (implementation spec)

Notation: `D` = labelled data of `n` events; `x` = 9 attributes; `y` = label (1=leakage). `Acc*` = ceiling. `c` = share of conflicting-label events. `D_tr`/`D_te` = train/test. `s(x)` = leakage score. `θ` = threshold, `θ*` = selected threshold. `r*` = target leakage recall. `a_max` = alert budget. `ε` = tolerance for preferring the tree. `P*` = final pipeline.

### Algorithm 1 — COMPUTE-CEILING
```
Input : D = {(x_i, y_i)}
Output: Acc*, c, L (combinations ranked by leakage rate)
1  V ← distinct feature vectors in D
2  for each v in V: n_v ← count(x=v); m_v ← count(x=v and y=1)
3  Acc* ← (1/n) · Σ_v max(m_v, n_v − m_v)          # Bayes-optimal accuracy
4  c    ← (1/n) · Σ_{v: 0 < m_v < n_v} n_v           # events with both labels
5  L    ← V sorted by m_v/n_v descending            # best achievable PR curve
6  return Acc*, c, L
```

### Algorithm 2 — TRAIN-AND-EVALUATE (leakage-safe)
```
Input : D; Models={DT,RF,XGBoost}; Balancers={none,class_weight,SMOTENC,SMOTE+ENN};
        grids Grid[m,b]; recall target r*; alert budget a_max; tolerance ε
Output: P*, θ*, rules R, test metrics
 1  (D_tr, D_te) ← StratifiedSplit(D, test_size=0.2)   # D_te LOCKED from here
 2  best ← none
 3  for m in Models:
 4    for b in Balancers:
 5      P ← Pipeline(Encoder, b, m)                     # all fitted steps inside
 6      G ← GridSearchCV(P, Grid[m,b], cv=StratifiedKFold(5),
                         scoring=leakage-class PR-AUC)
 7      G.fit(D_tr)                                      # preprocessing + SMOTE refit per fold
 8      if best is none or G.best_score > best.score: best ← (m,b,params,score)
 9  if a DT config scores within ε of best: best ← that DT   # interpretability tie-break
10  P* ← pipeline from best
11  s_oof ← CrossValPredictProba(P*, D_tr, cv=StratifiedKFold(5))
12  Θ ← { θ : Recall(s_oof,θ) ≥ r* AND Alerts(s_oof,θ) ≤ a_max }
13  if Θ ≠ ∅: θ* ← argmax_θ∈Θ Precision(s_oof,θ)
14  else:     θ* ← argmax_θ F1_leakage(s_oof,θ); report gap to r*
15  P*.fit(D_tr)
16  ŷ ← [ s(x) ≥ θ* ]  for x in D_te                    # FIRST and ONLY use of D_te
17  metrics ← Recall, Precision, F1, PR-AUC, MCC, BalancedAcc (ŷ, y_te)
18  compare metrics vs majority baseline, reference tree, Acc*
19  R ← ExtractRules(P*) if DT ; I ← PermImportance(P*, D_te)
20  run evasion test on modified leakage events; report recall drop
21  return P*, θ*, R, metrics
```

### Algorithm 3 — SCORE-EVENT (online)
```
Input : audit event e (JSON), P*, θ*
Output: {risk_score, label, rule}   # label ∈ {leakage, normal, review}
1  x ← MapFeatures(e)                 # event → 9 attributes
2  if x incomplete: alert analyst; return {null, "review", null}
3  s ← P*.predict_proba(x)[leakage]
4  if s ≥ θ*: label←"leakage"; rule←DecisionPath(P*,x); send alert(s,label,rule)
5  else:       label←"normal";  rule←null
6  log(e.id, s, label, latency)
7  return {risk_score=s, label, rule}
```

**Evasion test (step 20):** take true-leakage test events, flip the cheapest attribute an attacker could change (e.g. toggle an auth flag, change operation), re-score, and report how much recall drops. This measures robustness of the learned rule.

---

## 6. Prototype service spec

Pipeline: `audit event → feature mapper → scoring API (pipeline + θ*) → alert dashboard / SIEM`. Since there's no live cloud account, **replay the held-out test events as a JSON stream** through the same path and measure end-to-end latency.

**Scoring API — request / response contract:**

```jsonc
// POST /score  (request) — values as in the dataset (see section 3)
{
  "event_id": "evt-000123",
  "authority": "intern",                       // staff | manager | senior manager | intern | lead technician
  "through_pwd": 0, "through_pin": 1, "through_mfa": 0,
  "operation": "move", "data_modification": 0, // move | read | delete | write
  "confidential_data_access": 1, "confidential_file_transfer": 1,
  "external_destination": "external",          // internal | external
  "data_sensitivity": "high",                  // low | medium | high
  "hour": 2                                    // 0-23
}
// response
{
  "risk_score": 0.62,              // estimated P(leakage)
  "label": "leakage",              // decision at θ*  (or "review" if unmappable)
  "rule": "Confidential File Transfer = 1 AND External Destination = external AND ..."  // tree path; null for normal
}
```

- API: **FastAPI**. Load `P*` and `θ*` from disk (`joblib`). Validate input with Pydantic; unmappable/incomplete events return `label="review"` (never guess).
- Dashboard: a small web view (Streamlit is fine) showing score distribution, daily alert rate, latency, and the firing rule per alert. Allow storing an analyst verdict as a new label (for later retraining).
- Optional: forward alerts to a SIEM-style sink (log/JSON) as Komka et al. did with Splunk.

---

## 7. Suggested repo layout

```
.
├── CLAUDE.md
├── README.md
├── requirements.txt            # or pyproject.toml
├── data/
│   ├── raw/                     # Kaggle CSV (gitignored)
│   └── processed/
├── notebooks/
│   ├── 01_eda_and_audit.ipynb
│   ├── 02_ceiling.ipynb
│   └── 03_model_compare.ipynb
├── src/
│   ├── data.py                  # load, rename map, schema check, split
│   ├── ceiling.py               # Algorithm 1
│   ├── pipeline.py              # encoders, balancers, model factory
│   ├── train.py                 # Algorithm 2 (CLI entry point)
│   ├── threshold.py             # θ selection from OOF scores
│   ├── evaluate.py              # metrics vs baseline/reference/ceiling
│   ├── explain.py               # rule extraction + permutation importance
│   ├── evasion.py               # robustness test
│   └── score.py                 # Algorithm 3 (feature mapper + scorer)
├── service/
│   ├── api.py                   # FastAPI scoring service
│   ├── replay.py                # stream test events as JSON
│   └── dashboard.py             # Streamlit alert view
├── models/                      # P*, θ*, metadata (gitignored or DVC)
├── reports/
│   ├── figures/
│   └── metrics/                 # JSON/CSV results, reproducible
└── tests/
    ├── test_no_leakage.py       # asserts transformers aren't fit on test data
    ├── test_ceiling.py
    └── test_api.py
```

---

## 8. Tech stack & conventions

- **Python 3.11+**, `scikit-learn`, `imbalanced-learn` (for `SMOTENC`, `SMOTEENN`, and `imblearn.pipeline.Pipeline`), `xgboost`, `pandas`, `numpy`, `matplotlib`, `fastapi` + `uvicorn`, `pydantic`, `streamlit`, `joblib`, `pytest`.
- **Determinism:** set and thread a single `random_state=42` (or a `RANDOM_SEED` constant) through split, CV, models, and resamplers. Results must reproduce.
- **No notebooks-only logic:** core logic lives in `src/` modules with functions; notebooks import and call them. Everything a report figure depends on must be re-runnable from a script.
- **Every result is relative:** any reported metric is printed alongside the majority baseline, the reference tree (0.708 / 0.315), and `Acc*`.
- **Figures:** confusion matrix (leakage as positive), PR curve with the ceiling PR curve overlaid, threshold sweep (recall & alert-rate vs θ), feature/permutation importance, the final tree. Save to `reports/figures/`.
- **Tests:** include a leakage-safety test that fails if any transformer or resampler sees test data. This is the project's signature claim — guard it with code.
- **Comments:** mark in code the exact lines where methodological leakage is prevented (mirror Algorithm 2's comments).

---

## 9. How to work with me (Claude Code)

- When unsure about a column name, value range, or the real class balance, **inspect the actual CSV and tell me what you found** before coding against assumptions.
- Prefer small, verifiable steps: reproduce baseline → ceiling → one leakage-safe model → compare → threshold → service.
- If a change would (even subtly) let test data influence training, stop and flag it rather than proceeding.
- Keep the Decision Tree in play as the interpretable default; only prefer RF/XGBoost if they clearly beat it against the ceiling.
- Honesty over headline numbers: if the ceiling caps recall, say so plainly in `README.md` and the reports.
