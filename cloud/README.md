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
