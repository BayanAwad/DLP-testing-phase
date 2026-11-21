"""Short demo: from raw Nextcloud audit-log lines to the model's decision.

    .venv\\Scripts\\python cloud\\demo.py            # three real requests from the day1 run
    .venv\\Scripts\\python cloud\\demo.py <reqId>    # any other request id

Runs offline (no Docker): the same Connector and Scorer code as the live run,
on lines taken from cloud/logs/audit.log. File tags and user groups, which the
live connector reads from the Nextcloud database, come from the run's saved
snapshot. The true label is printed last, only for comparison.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from connector import Connector, read_entries  # noqa: E402
from src.score import Scorer  # noqa: E402

RUN = HERE / 'runs' / 'day1'
LOG = HERE / 'logs' / 'audit.log'
DEMO = [('a planned leak: confidential file shared by public link at night', 'cAI0ABKIT3SFwZIeEoSu'),
        ('normal work: an ordinary file read at midday', 'Mj9zOLtAmJxRdJB5M7Lh'),
        ('a planned leak the model misses: confidential file shared internally in office hours', None)]


class SnapshotLookup:
    """Tags and groups as the database held them during the run."""

    def __init__(self, events):
        self.file_tags, self.user_groups = {}, {}
        for e in events:
            tags = (['confidential'] if e['confidential_data_access'] else []) + [f'sensitivity-{e["data_sensitivity"]}']
            self.file_tags[e['_file_id']] = tags
            self.user_groups[e['_user']] = [e['authority'].replace(' ', '-')]

    def tags(self, file_id):
        return self.file_tags.get(file_id, [])

    def groups(self, user):
        return self.user_groups.get(user, [])


def load(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(l) for l in f if l.strip()]


def show(title, req_id, lines_by_req, conn, scorer, labels):
    print('=' * 92)
    print(title.upper())
    print('-' * 92)
    entries = lines_by_req[req_id]
    print(f'1) RAW AUDIT LOG  (cloud/logs/audit.log, {len(entries)} line(s) with reqId {req_id})')
    for e in entries:
        print(f'   {e["time"]}  user={e["user"]}')
        print(f'      {e["message"][:150]}')
    ev = conn.event(req_id, entries)
    print('\n2) MODEL EVENT  (what connector.py builds: the 11 attributes)')
    for k, v in ev.items():
        if not k.startswith('_'):
            print(f'   {k:<28} {v}')
    out = scorer.score(ev)
    print(f'\n3) DECISION  (final tree, threshold {scorer.theta:.3f})')
    print(f'   risk score  {out["risk_score"]:.3f}')
    print(f'   label       {out["label"].upper()}')
    if out['rule']:
        print('   rule        IF ' + out['rule'].replace(' AND ', '\n                  AND '))
    truth = labels[req_id]
    print(f'\n4) TRUE LABEL  (from labels.jsonl, never seen by the connector): '
          f'{"LEAK" if truth["label"] else "normal"} ({truth["kind"]})\n')


def main():
    labels = {l['req_id']: l for l in load(RUN / 'labels.jsonl')}
    events = load(RUN / 'events.jsonl')
    missed = next(e['event_id'] for e in events
                  if e['event_id'] in labels and labels[e['event_id']]['kind'] == 'leak-internal-stage'
                  and e['_action'].startswith('share') and e['label'] == 'normal' and 9 <= e['hour'] <= 17)
    demo = [(t, r or missed) for t, r in DEMO] if len(sys.argv) == 1 else [('request ' + sys.argv[1], sys.argv[1])]

    # replay the log in order so the connector learns each client's login method, as it does live
    lines_by_req, order = {}, []
    with open(LOG, encoding='utf-8') as f:
        for e in read_entries(f):
            if e['reqId'] not in lines_by_req:
                order.append(e['reqId'])
            lines_by_req.setdefault(e['reqId'], []).append(e)
    conn = Connector(SnapshotLookup(events))
    scorer = Scorer()
    wanted = {r for _, r in demo}
    for req_id in order:
        if req_id in wanted:
            break
        conn.event(req_id, lines_by_req[req_id])          # warms up login sessions, as the live connector does
    for title, req_id in demo:
        show(title, req_id, lines_by_req, conn, scorer, labels)


if __name__ == '__main__':
    main()
