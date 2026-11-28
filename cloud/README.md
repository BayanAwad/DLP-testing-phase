# Cloud test environment

A private cloud (Nextcloud in Docker) used to test the model on real cloud audit logs: test users in the dataset's roles do normal work and planned leaks, a connector turns the audit log into the model's 11 attributes, and the results are compared with the true labels.

## Pieces

| File | Does |
|---|---|
| `docker-compose.yml` | Nextcloud 31 + MariaDB, Nextcloud at http://localhost:8080 |
| `setup.py` | audit log, 5 role groups, 10 test users, file tags, each user's login method |
| `nc.py` | acts as a test user (password, app password or browser + TOTP login) |
| `scenario.py` | labelled activity: normal work and four kinds of planned leak |
| `connector.py` | audit log → model events → risk score, label and rule; alerts to `logs/dlp_alerts.jsonl` |
| `evaluate.py` | joins true labels to scored events → `reports/cloud/<run>/` |

## Results: 24-hour live run `day1` (4–5 Nov 2026)

320 episodes (74 leaks) by 10 test users over a real day; 433 labelled file actions, all found in the audit log and scored live. Full tables in `reports/cloud/day1/`.

| Measure | Cloud run | Kaggle test set |
|---|---|---|
| Recall (per action) | **0.921** | 0.827 |
| Precision (per action) | **0.796** | 0.507 |
| Alert rate | 44% | 51% |
| Leak episodes caught | 72 / 74 (97%) | |
| Normal episodes with an alert | 39 / 246 (16%) | |
| Event lag, log line → scored (median / p95) | 2.6 s / 12 s | |
| Scoring time (median) | 3.4 ms | |

- **All 11 attributes recovered for 100% of actions;** the login method matched the true one for all 433 (password 113, app password 128, TOTP 192).
- **False alarms come from confidential files:** 83% of normal reads of a confidential file and 65% of normal internal shares of one raise an alert; other normal work almost never does (≤ 6%).
- **Evasion, on real logs:** a confidential file shared by public link was caught every time, at night and in office hours alike. An internal share to an accomplice was caught in 46% of cases during office hours (80% at night), and is indistinguishable from a normal internal share of a confidential file (65% alerted).
- **Caveat:** the leaks were written by us with the attributes the model relies on (confidential file + share), and normal users never share confidential files externally, so these numbers are optimistic about real insiders. What the run shows for real: the attributes can be rebuilt from cloud logs, scoring works live within seconds, and internal staging in office hours remains the weak spot.

## Network view (stage 4, steps 1–2 done)

The audit log says *who did what to which file*; it has no byte counts or destinations. The lab now also records the network side:

- **Two lab networks** in `docker-compose.yml`: `office` (10.10.0.0/24) and `internet` (203.0.113.0/24, a range reserved for tests). Test users work through the **office gateway** (port 8081); outside receivers who open public links come through **internet gateways** (8091 partner, 8092 and 8093 unknown receivers). Each gateway is a small nginx proxy with a fixed address, so every transfer has a real source and destination.
- **Web access log** `logs/access.log` (`apache/dlp-access.conf`): one JSON line per request with the peer address, bytes out and in, duration and Nextcloud's request id, which joins it to the audit log's user and file.
- **`flows.py`** turns it into transfer records (peer, zone office/internet, kind such as `link-download`, bytes out) and summarises data leaving the cloud by destination. `nc.public_download(url, via)` plays an outside receiver.

- **Zeek flow sensors** (`zeek-office`, `zeek-internet`, config in `zeek/dlp.zeek`) watch each lab network's bridge and write `logs/zeek/<network>/conn.log`: one JSON record per connection with both addresses and ports, duration, bytes and packets each way. **`zeekflows.py`** links each flow to its web request by client address and port, so a flow is tied to its request id, user and file.
- **Scenario** (new runs only): files now have realistic sizes (confidential 0.4–1.8 MB, ordinary 5–160 KB). Every public link is opened by someone outside: normal links mostly by the partner, leaked ones mostly by unknown receivers (sometimes the partner, so a new address alone is not the answer). The staged leak now goes on: the internal accomplice links the file out and an outsider downloads it. Outside downloads are labelled `download:<gateway>`; the tree's evaluation leaves them out, and the connector skips public-link requests (they belong to the network side).
- Smoke check (`net-smoke2`, 30 episodes): all 18 outside downloads appear in the access log and are linked to a Zeek flow with the same byte count.

Next: the network detector (volume and destination rules plus an anomaly model) combined with the tree's alerts, and a labelled run to evaluate it.

## Wazuh SIEM (optional, stage 3)

`wazuh/` adds a single-node Wazuh stack that reads the audit log and the model's
alert feed, so rule-based alerts (volume, failed logins, privilege changes, log
tampering) sit next to the model's ML alerts. See `wazuh/README.md`. Not started
or verified yet; the roadmap is in `ROADMAP.md`.

## How the attributes are recovered

| Model attribute | From the cloud |
|---|---|
| Authority | the user's Nextcloud group |
| Through_pwd / Through_pin / Through_MFA | the login lines of the request: password (1 login attempt), app password (2 attempts, used as the PIN analogue), browser login followed by a TOTP success; later requests reuse their client's session method |
| File Operation | accessed → read, written → write, renamed → move, deleted → delete, shared → move |
| Data Modification | 1 for write and delete |
| Confidential Data Access | the file carries the `confidential` tag |
| Confidential File Transfer | a confidential file is shared |
| External Destination | public link, email or federated share → external; share with a user or group → internal |
| Data Sensitivity Level | `sensitivity-low/medium/high` tag (untagged → low) |
| hour | the log entry's time, in local time |

File tags are not written to the audit log, so the connector reads them (and user groups) from the Nextcloud database, as a SIEM enriches events.

## Run

```bash
cd cloud
docker compose up -d
cd ..
.venv\Scripts\python cloud\setup.py
.venv\Scripts\python cloud\scenario.py --run smoke --episodes 30 --mode now     # quick check
.venv\Scripts\python cloud\connector.py --run smoke
.venv\Scripts\python cloud\evaluate.py --run smoke
```

## The 24-hour live run

```bash
powershell -ExecutionPolicy Bypass -File cloud\run.ps1             # starts the scenario and the connector in two windows
powershell -ExecutionPolicy Bypass -File cloud\run.ps1 -Resume     # continues after a pause or a restart
.venv\Scripts\python cloud\evaluate.py --run day1                 # after the scenario window prints "done"
```

- **Pause:** Ctrl+C in both windows (scenario first). Resume with `-Resume`. A restart of the PC is fine too: open Docker Desktop, wait for "Engine running", then resume.
- Episodes whose planned time passed during a pause move to the same time of day on a later day, so their `hour` stays as planned; the run gets longer by the length of the pause.
- The connector replays the log from the start after a restart (to rebuild login sessions) and never scores a request twice. It stops by itself when the run has finished.
- The PC must not sleep while the run is going.

Credentials are generated into `cloud/.env` and `cloud/.state.json`; both stay out of git.
