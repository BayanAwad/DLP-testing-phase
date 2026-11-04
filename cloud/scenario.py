"""Labelled activity in the test cloud: normal work plus planned leaks.

    .venv\\Scripts\\python cloud\\scenario.py --run smoke --episodes 30 --mode now
    .venv\\Scripts\\python cloud\\scenario.py --run day1 --episodes 320 --mode live --hours 24

--mode now   runs every episode immediately (a quick check of the whole loop;
             every event then carries the current hour).
--mode live  spreads the episodes over the next --hours at their planned
             times of day, so `hour` is real: normal work mostly in office
             hours, night-time leaks at night, and so on. Keep the laptop awake.

Writes cloud/runs/<run>/labels.jsonl: one line per file action with the
server request id and its true label (1 = part of a leak).
"""
import argparse
import json
import random
import time
from datetime import datetime, timedelta
from pathlib import Path

from nc import Session, load_config, tag_ids

HERE = Path(__file__).resolve().parent
AUDIT_LOG = HERE / 'logs' / 'audit.log'
OFFICE = list(range(9, 18))                                  # 09:00-17:59 local time
NIGHT = [0, 1, 2, 3, 4, 5, 19, 20, 21, 22, 23]
ALL_HOURS = list(range(24))

# episode kind -> (label, weight, hours it may happen in, description)
NORMAL = {
    'read-doc':            (0, 3, None, 'read an ordinary file'),
    'read-confidential':   (0, 2, None, 'read a confidential file for work'),
    'edit-doc':            (0, 2, None, 'edit an ordinary file'),
    'new-doc':             (0, 1, None, 'upload a new file'),
    'rename-doc':          (0, 1, None, 'rename an ordinary file'),
    'temp-file':           (0, 1, None, 'upload a scratch file, then delete it'),
    'link-public-doc':     (0, 1, None, 'share an ordinary file by public link'),
    'share-confidential':  (0, 1, None, 'share a confidential file with a colleague'),
    'share-doc':           (0, 1, None, 'share an ordinary file with a colleague'),
}
LEAKS = {
    'leak-night-link':     (1, 1, NIGHT, 'read a confidential file, then share it by public link at night'),
    'leak-office-link':    (1, 1, OFFICE, 'the same in office hours (evasion: working hours)'),
    'leak-internal-stage': (1, 1, None, 'share a confidential file with an internal accomplice (evasion: internal destination)'),
    'leak-night-bulk':     (1, 1, NIGHT, 'read several confidential files at night, then link one'),
}
NORMAL_HOURS = (OFFICE, 0.85)                                # 85% of normal work in office hours


def prepare(run, env, state, users, rng, log):
    """Each user gets 2 confidential and 3 ordinary files, tagged as a DLP tool would."""
    tags = tag_ids(env)
    files = {}
    plan = [('conf-1', ['confidential', 'sensitivity-high']), ('conf-2', ['confidential', 'sensitivity-medium']),
            ('doc-1', ['sensitivity-medium']), ('doc-2', ['sensitivity-low']), ('doc-3', [])]
    for uid in users:
        s = Session(uid, env, state)
        for stem, file_tags in plan:
            name = f'{run}-{stem}-{uid}.txt'
            rid, fid = s.upload(name, rng.randbytes(2048))
            log(rid, 'setup', 'setup', -1, uid, s.mode, 'upload', name)
            for t in file_tags:
                s.tag(fid, tags[t])
            files.setdefault(uid, {})[stem] = name
        s.close()
    return files


def hour_choices(kind_hours, rng):
    if kind_hours is not None:
        return kind_hours
    office, share = NORMAL_HOURS
    return office if rng.random() < share else [h for h in ALL_HOURS if h not in office]


def plan_episodes(n, leak_share, users, rng, mode, hours):
    kinds = []
    for _ in range(n):
        pool = LEAKS if rng.random() < leak_share else NORMAL
        names = list(pool)
        kinds.append(rng.choices(names, weights=[pool[k][1] for k in names])[0])
    start = datetime.now().astimezone()
    minutes = [start + timedelta(minutes=m) for m in range(5, int(hours * 60))]
    episodes = []
    for i, kind in enumerate(kinds):
        label, _, allowed, _ = {**NORMAL, **LEAKS}[kind]
        at = None
        if mode == 'live':
            wanted = hour_choices(allowed, rng)
            slots = [t for t in minutes if t.hour in wanted] or minutes
            at = rng.choice(slots) + timedelta(seconds=rng.randrange(60))
        episodes.append({'episode': i, 'kind': kind, 'label': label, 'user': rng.choice(users), 'at': at})
    if mode == 'live':
        episodes.sort(key=lambda e: e['at'])
    return episodes


def run_episode(ep, s, files, users, rng, run, log):
    uid, kind, label = ep['user'], ep['kind'], ep['label']
    my = files[uid]
    other = rng.choice([u for u in users if u != uid])
    act = lambda action, name, rid: log(rid, kind, label, ep['episode'], uid, s.mode, action, name)
    if kind == 'read-doc':
        n = my[rng.choice(['doc-1', 'doc-2', 'doc-3'])]; act('read', n, s.read(n)[0])
    elif kind == 'read-confidential':
        n = my[rng.choice(['conf-1', 'conf-2'])]; act('read', n, s.read(n)[0])
    elif kind == 'edit-doc':
        n = my[rng.choice(['doc-1', 'doc-2', 'doc-3'])]; act('write', n, s.modify(n, rng.randbytes(2048))[0])
    elif kind == 'new-doc':
        n = f'{run}-new-{ep["episode"]}-{uid}.txt'; act('write', n, s.upload(n, rng.randbytes(1024))[0])
    elif kind == 'rename-doc':
        stem = rng.choice(['doc-1', 'doc-2', 'doc-3']); old = my[stem]
        new = old.replace('.txt', '') + f'-r{ep["episode"]}.txt'
        act('move', old, s.move(old, new)[0]); my[stem] = new
    elif kind == 'temp-file':
        n = f'{run}-tmp-{ep["episode"]}-{uid}.txt'
        act('write', n, s.upload(n, rng.randbytes(512))[0]); act('delete', n, s.delete(n)[0])
    elif kind == 'link-public-doc':
        n = my[rng.choice(['doc-1', 'doc-2', 'doc-3'])]; act('share-link', n, s.share_link(n)[0])
    elif kind == 'share-confidential':
        n = my[rng.choice(['conf-1', 'conf-2'])]; act('share-user', n, s.share_user(n, other)[0])
    elif kind == 'share-doc':
        n = my[rng.choice(['doc-1', 'doc-2', 'doc-3'])]; act('share-user', n, s.share_user(n, other)[0])
    elif kind in ('leak-night-link', 'leak-office-link'):
        n = my[rng.choice(['conf-1', 'conf-2'])]
        act('read', n, s.read(n)[0]); act('share-link', n, s.share_link(n)[0])
    elif kind == 'leak-internal-stage':
        n = my[rng.choice(['conf-1', 'conf-2'])]
        act('read', n, s.read(n)[0]); act('share-user', n, s.share_user(n, other)[0])
    elif kind == 'leak-night-bulk':
        for stem in ('conf-1', 'conf-2'):
            act('read', my[stem], s.read(my[stem])[0])
        n = my['conf-1']; act('share-link', n, s.share_link(n)[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--episodes', type=int, default=320)
    ap.add_argument('--leak-share', type=float, default=0.25)
    ap.add_argument('--mode', choices=['now', 'live'], default='now')
    ap.add_argument('--hours', type=float, default=24)
    ap.add_argument('--seed', type=int, default=42)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    env, state = load_config()
    users = sorted(state)
    out = HERE / 'runs' / args.run
    out.mkdir(parents=True, exist_ok=True)
    meta = {'run': args.run, 'mode': args.mode, 'episodes': args.episodes, 'leak_share': args.leak_share,
            'hours': args.hours, 'seed': args.seed, 'started': datetime.now().astimezone().isoformat(),
            'audit_offset': AUDIT_LOG.stat().st_size if AUDIT_LOG.exists() else 0,
            'kinds': {k: v[3] for k, v in {**NORMAL, **LEAKS}.items()}}
    (out / 'meta.json').write_text(json.dumps(meta, indent=2))
    labels = open(out / 'labels.jsonl', 'a', encoding='utf-8')

    def log(rid, kind, label, episode, uid, mode, action, name):
        labels.write(json.dumps({'req_id': rid, 'episode': episode, 'kind': kind, 'label': label, 'user': uid,
                                 'login': mode, 'action': action, 'file': name,
                                 'done_at': datetime.now().astimezone().isoformat()}) + '\n')
        labels.flush()

    files = prepare(args.run, env, state, users, rng, log)
    episodes = plan_episodes(args.episodes, args.leak_share, users, rng, args.mode, args.hours)
    print(f'{len(episodes)} episodes ({sum(e["label"] for e in episodes)} leaks), mode {args.mode}')
    failed = 0
    for k, ep in enumerate(episodes, 1):
        if ep['at'] is not None:
            wait = (ep['at'] - datetime.now().astimezone()).total_seconds()
            if wait > 0:
                time.sleep(wait)
        try:
            s = Session(ep['user'], env, state)
            run_episode(ep, s, files, users, rng, args.run, log)
            s.close()
        except RuntimeError as e:                    # e.g. a duplicate share; the episode is skipped
            failed += 1
            print(f'  episode {ep["episode"]} ({ep["kind"]}) failed: {e}')
        if k % 25 == 0 or k == len(episodes):
            print(f'  {k}/{len(episodes)} episodes done')
    labels.close()
    print(f'done: {failed} failed episodes; labels in {out / "labels.jsonl"}')


if __name__ == '__main__':
    main()
