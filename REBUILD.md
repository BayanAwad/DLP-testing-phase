# REBUILD.md — recreate this whole project on a new PC

**For Claude (Claude Code) on a new machine.** The person who gave you this file wants the full project rebuilt and every result reproduced, step by step, exactly as it was done the first time. Read `CLAUDE.md` first (the project rules: Rule A no evaluation leakage, Rule B ceiling first), then work through the stages below **in order**. After each stage, compare your output with the "Check" numbers and tell the person what matched and what didn't before moving on. Don't skip the checks, and don't change code to make a number match: if something differs, find out why and report it.

What the project is: a decision tree that flags cloud-storage events as `normal` or `leakage` (Kaggle data), evaluated without methodological leakage, then tested on a real private cloud (Nextcloud in Docker) with test users doing normal work and planned, labelled leaks, plus a network view (destinations, bytes, Zeek flows) with a second, rule-based detector. Everything is defensive: the "leaks" are labelled test cases the scenario script performs against a lab cloud that runs only on this PC.

---

## 0. What you need

| Need | Version used originally | Notes |
|---|---|---|
| Windows 11 | 11 Pro | Commands below are PowerShell. On macOS/Linux use `.venv/bin/python` and `/` paths. |
| Python | 3.14.6 (3.11+ works) | |
| Git | any | |
| Docker Desktop | 29.x, WSL 2 engine | Only for stages 5–8. About 4 GB of images. |
| Kaggle account | | To download the dataset. |
| Disk / RAM | ~10 GB / 8 GB | |

The PC must not sleep during the live cloud runs (stages 6–7).

## 1. Get the code

The code is the private GitHub repository `BayanAwad/DLP-testing-phase` (branch `main`). The owner must add the person as a collaborator, or send a zip of the repository.

```powershell
git clone https://github.com/BayanAwad/DLP-testing-phase.git data-leakage-detection
cd data-leakage-detection
```

**Not in git** (each is rebuilt by a step below): `data/raw/*.csv` (stage 2), `models/*.joblib` (stages 3 and 7), `cloud/.env` and `cloud/.state.json` (generated credentials, stage 5), `cloud/logs/` and `cloud/runs/` (the live cloud logs and run labels, stages 5–7), `reports/service/` (stage 4).

## 2. Python environment and dataset

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Download the dataset from Kaggle, “Data Leakage Detection” by syedmarslanalvi (https://www.kaggle.com/datasets/syedmarslanalvi/data-leakage-detection), and save the CSV as `data/raw/Data_Leakage_Detection.csv`.

**Check:** run `src.data.audit` (see `src/data.py`). Expect 49,500 rows, 15 columns, 34,105 normal / 15,395 leakage (68.9% / 31.1%), about 1% blanks in every attribute column. The schema table is in `CLAUDE.md` section 3.

## 3. The model (Kaggle part): baseline, ceiling, comparison, threshold, test

```powershell
.venv\Scripts\python -m src.train      # about 1 minute; writes reports/metrics, reports/figures, models/final_tree.joblib
.venv\Scripts\python -m pytest         # all tests must pass
```

This is deterministic (`random_state=42` everywhere). With the library versions in `requirements.txt` the numbers should match **exactly**; `tests/test_reproduces_notebook.py` checks them against `reports/notebook_reference/`.

**Check** `reports/metrics/test_results.csv` (test set, 9,900 events, opened once):

| | PR-AUC | Recall | Precision | MCC | Alert rate |
|---|---|---|---|---|---|
| Majority (always normal) | 0.311 | 0 | 0 | 0 | 0 |
| Reference tree (article) | 0.452 | 0.101 | 0.550 | 0.127 | 0.057 |
| Final tree (θ* = 0.416) | 0.609 | 0.827 | 0.507 | 0.429 | 0.508 |

and `reports/metrics/run_info.json`: final tree entropy, `max_depth=10`, `min_samples_leaf=20`, 11 features (the article's 9 + External Destination + hour), threshold 0.41621, recall target 0.8. The ceiling (`ceiling.csv`): Acc* 0.743 with the article's nine attributes, 0.779 with External Destination; 85–91% of events share their attribute combination with the other label. The full write-up is `README.md`.

## 4. Scoring service (API + dashboard)

```powershell
.venv\Scripts\python -m service.replay                       # replays the 9,900 test events through the API
.venv\Scripts\python -m streamlit run service/dashboard.py   # alert dashboard
.venv\Scripts\python -m uvicorn service.api:app --port 8000  # standalone API: POST /score, GET /health
```

**Check:** the replay's labels agree with the test results above, and `reports/service/replay_log.jsonl` exists. `.claude/launch.json` already defines `dashboard` and `api` for the preview pane.

## 5. The private cloud (Nextcloud in Docker)

Start Docker Desktop and wait for “Engine running”, then:

```powershell
cd cloud
docker compose up -d          # Nextcloud 31, MariaDB, 4 nginx gateways, 2 Zeek sensors
cd ..
.venv\Scripts\python cloud\setup.py                     # audit log, 5 role groups, 10 test users, tags, login methods
.venv\Scripts\python cloud\scenario.py --run smoke --episodes 30 --mode now --seed 42
.venv\Scripts\python cloud\connector.py --run smoke
.venv\Scripts\python cloud\evaluate.py --run smoke
```

`setup.py` writes `cloud/.env` and `cloud/.state.json` (passwords, app passwords, TOTP secrets); never commit them. Nextcloud is at http://localhost:8080; the gateways are on 8081 (office), 8091 (partner), 8092 and 8093 (outside receivers). How it fits together: `cloud/README.md`.

**Check:** every labelled action is found in the audit log (`actions without an event` = 0), all 11 attributes are recovered, and the login method matches the planned one for every action.

## 6. The 24-hour live run (`day1`)

```powershell
powershell -ExecutionPolicy Bypass -File cloud\run.ps1            # scenario + connector in two windows, 320 episodes over 24 h, seed 42
powershell -ExecutionPolicy Bypass -File cloud\run.ps1 -Resume    # after a pause or a PC restart
.venv\Scripts\python cloud\evaluate.py --run day1                 # after the scenario window prints "done"
```

**Check** against `reports/cloud/day1/summary.json` (the original run, in git). Live runs use real clock times, so expect numbers **close to, not identical to**, the original: recall ≈ 0.92, precision ≈ 0.80, alert rate ≈ 44%, 72 of 74 leak episodes caught, 39 of 246 normal episodes alerted, median event lag a few seconds, scoring ≈ 3 ms.

## 7. Network view (where data goes, how much, the flows)

The lab has an office network (10.10.0.0/24) and a stand-in internet (203.0.113.0/24, a range reserved for tests). Apache writes a JSON access log with bytes and request ids, Zeek writes connection records, and `cloud/netdetect.py` runs 5 rules plus an Isolation Forest. **The detector is fitted only on a separate run without leaks** (the network form of Rule A).

Quick check (about 30 minutes):

```powershell
.venv\Scripts\python cloud\scenario.py --run net-base --episodes 70 --leak-share 0 --mode now --gap 6 --seed 21
.venv\Scripts\python cloud\connector.py --run net-base
.venv\Scripts\python cloud\scenario.py --run net-eval --episodes 100 --leak-share 0.3 --mode now --gap 6 --seed 31
.venv\Scripts\python cloud\connector.py --run net-eval
.venv\Scripts\python cloud\evaluate.py --run net-eval
.venv\Scripts\python cloud\netdetect.py fit --run net-base
.venv\Scripts\python cloud\netdetect.py eval --run net-eval
```

Short live run (about 3 h 15 min; what the demo in stage 8 uses):

```powershell
.venv\Scripts\python cloud\scenario.py --run short-base --episodes 30 --leak-share 0 --mode live --hours 1 --seed 51
.venv\Scripts\python cloud\connector.py --run short-base
.venv\Scripts\python cloud\scenario.py --run short-eval --episodes 60 --leak-share 0.3 --mode live --hours 2 --seed 61
.venv\Scripts\python cloud\connector.py --run short-eval
.venv\Scripts\python cloud\evaluate.py --run short-eval
.venv\Scripts\python cloud\netdetect.py fit --run short-base
.venv\Scripts\python cloud\netdetect.py eval --run short-eval
```

**Check** against `reports/cloud/net-eval/` and `reports/cloud/short-eval/` (`network_summary.json`). Expected pattern, per episode:

| | net-eval (quick) | short-eval (live) |
|---|---|---|
| Tree alone: leaks caught / normal alerted | 19/19 / 23 of 81 | 19/19 / 11 of 41 |
| Network alone | 18/19 / 7 of 81 | 18/19 / 8 of 41 |
| Both agree | 18/19 / 4 of 81 | 18/19 / 0 of 41 |

The leak the network side misses goes to the approved partner `203.0.113.21`, which is on the allow-list by design. Counts can shift by one or two because times and file sizes depend on the clock; the pattern (both agreeing removes most false alarms; the partner is the blind spot) should hold.

## 8. Demos and PDFs

```powershell
.venv\Scripts\python cloud\demo.py       # log line -> 11 attributes -> tree -> alert, 3 real cases from day1
.venv\Scripts\python cloud\netdemo.py    # network view, 3 real cases from short-eval
.venv\Scripts\python -m src.showcase       # figures for the API, evasion test and cloud run
.venv\Scripts\python -m src.api_cloud_pdf  # reports/API_and_Cloud_Build.pdf
.venv\Scripts\python -m src.full_report_pdf  # reports/Full_Project_Report.pdf
.venv\Scripts\python -m src.log_flow_pdf     # reports/Log_to_Alert_Process.pdf
```

Both demos pause at each step (Enter); `--no-pause` prints everything. They read `cloud/logs/` and `cloud/runs/`, so they need stages 6 and 7 first. `demo.py` and `netdemo.py` name a few request ids and an episode number from the original runs: on a new machine those ids won't exist, so pick the equivalent cases from the new run (same episode kinds: a night public-link leak, an ordinary midday read, a missed `leak-internal-stage` share; a staged leak, a confidential office read, a leak to the partner) and update the `CASES` lists.

Optional, not verified originally: Wazuh SIEM in `cloud/wazuh/` (see its README; ~6–8 GB RAM more).

---

## Pitfalls already solved (don't rediscover them)

- **Unicode output on Windows:** set `PYTHONIOENCODING=utf-8` when printing PDF text or non-ASCII output.
- **Empty Apache access log:** the vhost's `CustomLog` overrides server-wide logs; that is why `cloud/apache/000-default.conf` is mounted with the `dlpjson` format.
- **Public downloads bypassing a gateway:** Nextcloud redirects absolutely; the gateway template has `proxy_redirect` and `absolute_redirect off`. Don't remove them.
- **HTTP 429 on TOTP logins in quick mode:** all users share the office gateway's address, so use `--gap 6` with `--mode now`. Live mode is fine.
- **Zeek wiping its logs on restart:** each Zeek start writes to its own `start-<time>/` folder and `zeekflows.py` reads `**/conn.log`.
- **Baseline taking in the evaluation run:** a run's window ends at its `finished` time + 1 s, and each run only counts files whose names start with the run name.
- **Docker Desktop needs to be running** before `docker compose`; after a PC restart, wait for “Engine running”, then `run.ps1 -Resume` for an unfinished live run.
- The connector skips public-link requests: those belong to the network side, and the tree's evaluation leaves out `download:*` actions.

## Rules while rebuilding

- Follow `CLAUDE.md`: split before fitting, everything fitted inside a Pipeline, threshold from out-of-fold scores, the test set opened once. Fit the network detector only on a leak-free run.
- Report every number next to the majority baseline, the article's tree (0.708 accuracy / 0.315 recall) and the ceiling Acc*.
- Keep the lab on this PC: the gateways and the database bind to 127.0.0.1, and the "internet" is a reserved test range that isn't routed. Nextcloud's own port 8080 is published on all interfaces (as originally); on an untrusted network change it to `127.0.0.1:8080:80` in `cloud/docker-compose.yml`.
- If a stage's numbers differ, say so plainly with the actual numbers; honesty over headline numbers.
