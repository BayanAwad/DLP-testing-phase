"""Figures of the extended written report (evasion, service, cloud lab, network view, computers).

    .venv\\Scripts\\python -m src.report_figures      # -> reports/figures/report/

Charts are drawn from reports/metrics, reports/service and reports/cloud; the
diagrams describe cloud/docker-compose.yml and one real leak of the short-eval run.
"""
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.ticker import PercentFormatter

from .data import FIGURES, METRICS, ROOT

OUT = FIGURES / 'report'
NAVY, LIGHT, ORANGE, GREY = '#1F3864', '#9DB7DD', '#D9703A', '#5F6368'
FILL = {'blue': ('#DAE8FC', '#6C8EBF'), 'green': ('#D5E8D4', '#82B366'), 'yellow': ('#FFF2CC', '#D6B656'),
        'red': ('#F8CECC', '#B85450'), 'grey': ('#F5F5F5', '#7F7F7F'), 'white': ('#FFFFFF', '#7F7F7F')}
plt.rcParams.update({'font.family': ['Arial', 'DejaVu Sans'], 'font.size': 8.5, 'axes.spines.top': False,
                     'axes.spines.right': False})


def canvas(w, h, xmax, ymax):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, xmax); ax.set_ylim(0, ymax); ax.axis('off')
    return fig, ax


def box(ax, x, y, w, h, title, sub='', color='white', dashed=False, fs=8):
    f, e = FILL[color]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=0.7', fc=f, ec=e, lw=1,
                                ls='--' if dashed else '-', zorder=3))
    n = sub.count('\n') + 1 if sub else 0
    ax.text(x + w / 2, y + h / 2 + n * 1.05, title, ha='center', va='center', weight='bold', fontsize=fs, zorder=4)
    if sub:
        ax.text(x + w / 2, y + h / 2 - 1.35, sub, ha='center', va='center', fontsize=fs - 1, zorder=4, linespacing=1.25)


def arrow(ax, a, b, both=False, dashed=False, color='#222222'):
    ax.annotate('', xy=b, xytext=a, zorder=2,
                arrowprops=dict(arrowstyle='<|-|>' if both else '-|>', lw=1, color=color,
                                ls='--' if dashed else '-', shrinkA=0, shrinkB=0, mutation_scale=9))


def label(ax, x, y, t, fs=7, bg='white', **k):
    ax.text(x, y, t, ha='center', va='center', fontsize=fs, zorder=6, bbox=dict(fc=bg, ec='none', pad=0.8), **k)


def save(fig, name):
    fig.savefig(OUT / f'{name}.png', dpi=220, facecolor='white')
    plt.close(fig)


# ------------------------------------------------------------------ diagrams
def topology():
    fig, ax = canvas(7.3, 5.5, 110, 83)
    line = dict(color='#222222', lw=1, zorder=2)
    ax.add_patch(Rectangle((25, 1.5), 84, 80, fc='none', ec='#7F7F7F', ls=':', lw=1.1))
    ax.text(26, 79.3, 'Docker Engine (inside WSL 2)', fontsize=7.5, style='italic', color=GREY, va='center')
    ax.text(1, 79.3, 'Windows PC', fontsize=7.5, style='italic', color=GREY, va='center')
    ax.add_patch(Rectangle((27, 52), 55, 24, fc='#EEF4FC', ec='#6C8EBF', lw=.8, zorder=0))
    ax.text(28, 73.6, 'office network 10.10.0.0/24', fontsize=7.8, weight='bold', color=NAVY, va='center')
    ax.add_patch(Rectangle((27, 11), 55, 38, fc='#FDF3F2', ec='#B85450', lw=.8, zorder=0))
    ax.text(28, 46.6, '“internet” network 203.0.113.0/24', fontsize=7.8, weight='bold', color='#8A2E2A', va='center')

    box(ax, 1, 54, 16, 11, 'Employees', '10 test users\n(scenario.py)', 'blue')
    box(ax, 1, 21, 16, 13, 'Outside\nreceivers', '', 'red')
    box(ax, 1, 3, 16, 11, 'Analysis code', 'connector.py\nnetdetect.py', 'yellow')
    box(ax, 32, 54, 16, 11, 'gw-office', '10.10.0.10\nnginx', 'blue')
    for y, n, ip in ((35, 'gw-partner', '203.0.113.21'), (24.5, 'gw-ext-a', '203.0.113.22'),
                     (14, 'gw-ext-b', '203.0.113.23')):
        box(ax, 32, y, 16, 8, n, ip, 'red')
    box(ax, 90, 24, 17, 47, '', '', 'green')
    ax.text(98.5, 53, 'Nextcloud 31', ha='center', weight='bold', fontsize=8.6, zorder=5)
    ax.text(98.5, 46, 'Apache + PHP\nfiles, shares,\nlogins, audit log', ha='center', va='center', fontsize=7.2, zorder=5)
    label(ax, 98.5, 59.5, '10.10.0.2', bg=FILL['green'][0])
    label(ax, 98.5, 28.5, '203.0.113.2', bg=FILL['green'][0])
    box(ax, 90, 4, 17, 11, 'MariaDB 11.4', 'users, groups,\nfile tags', 'green')
    arrow(ax, (98.5, 24), (98.5, 15), both=True)
    label(ax, 98.5, 19.5, 'default network', 6.4)

    arrow(ax, (17, 59.5), (32, 59.5), both=True)
    label(ax, 24.3, 62.2, 'port 8081', 6.8)
    arrow(ax, (48, 59.5), (90, 59.5), both=True)
    label(ax, 56.5, 57, 'HTTP, port 80', 6.6, '#EEF4FC')
    ax.plot([17, 21], [27.5, 27.5], **line)
    ax.plot([21, 21], [18, 39], **line)
    ax.plot([59, 59], [18, 39], **line)
    for y, p in ((39, 8091), (28.5, 8092), (18, 8093)):
        ax.plot([48, 59], [y, y], **line)
        arrow(ax, (21, y), (32, y))
        label(ax, 24.3, y + 2.3, str(p), 6.8)
    arrow(ax, (59, 28.5), (90, 28.5), both=True)
    label(ax, 74, 26, 'HTTP, port 80', 6.6, '#FDF3F2')

    box(ax, 63, 65.5, 17, 8.5, 'zeek-office', 'br-dlp-office', 'yellow')
    ax.plot([71.5, 71.5], [65.5, 59.5], ls='--', color='#A07C10', lw=1.1, zorder=2)
    box(ax, 63, 37, 17, 8.5, 'zeek-internet', 'br-dlp-inet', 'yellow')
    ax.plot([71.5, 71.5], [37, 28.5], ls='--', color='#A07C10', lw=1.1, zorder=2)
    arrow(ax, (90, 6.8), (17, 6.8))
    label(ax, 53, 6.8, 'log files (shared folder cloud/logs) and database lookups (port 3307)', 6.8)
    save(fig, 'topology')


def sequence(name, actors, steps, h):
    """actors: (title, subtitle, colour); steps: (from, to, text[, reply]); from == to draws a record box."""
    n, height = len(actors), h * 15
    fig, ax = canvas(7.3, h, 110, height)
    top = height - 9
    xs = [9 + i * (92 / (n - 1)) for i in range(n)]
    for x, (t, s, c) in zip(xs, actors):
        box(ax, x - 8.6, top, 17.2, 8, t, s, c, fs=7.6)
        ax.plot([x, x], [1, top], color='#9A9A9A', lw=.8, ls=(0, (3, 3)), zorder=1)
    y = top - 5
    for i, st in enumerate(steps, 1):
        a, b, t = st[:3]
        if a == b:
            box(ax, xs[a] - 14, y - 3.6, 28, 5.6, t, '', 'yellow', fs=6.7)
            label(ax, xs[a] - 16, y - .8, str(i), 7, weight='bold', color='#9B1B30')
            y -= 9
        else:
            arrow(ax, (xs[a], y), (xs[b], y), dashed=len(st) > 3)
            label(ax, (xs[a] + xs[b]) / 2, y + 1.9, f'{i}  {t}', 6.7)
            y -= 6.6
    save(fig, name)


def flow_office():
    sequence('flow_office',
             [('Employee', 'intern-02', 'blue'), ('gw-office', '10.10.0.10', 'blue'),
              ('zeek-office', 'passive sensor', 'yellow'), ('Nextcloud', '10.10.0.2', 'green'),
              ('MariaDB', 'default network', 'green')],
             [(0, 1, 'GET file, port 8081'),
              (1, 3, 'same request, now from 10.10.0.10:45904'),
              (3, 4, 'user, rights, file'), (4, 3, 'allowed', 1),
              (3, 1, 'file content: 937,760 bytes', 1), (1, 0, 'file content', 1),
              (3, 3, 'audit.log + access.log\nsame request id'),
              (2, 2, 'conn.log: one record,\n937,760 bytes, 0.047 s')], 4.6)


def flow_outside():
    sequence('flow_outside',
             [('Employee', 'manager-02', 'blue'), ('gw-office', '10.10.0.10', 'blue'),
              ('Nextcloud', 'both networks', 'green'), ('gw-ext-a', '203.0.113.22', 'red'),
              ('Outside receiver', 'no account', 'red')],
             [(0, 1, 'create public link'), (1, 2, 'POST …/shares'), (2, 1, 'link with token', 1), (1, 0, 'link', 1),
              (0, 4, 'the link is passed on outside the cloud (no log sees this step)', 1),
              (4, 3, 'open link, 8092'), (3, 2, 'GET /s/<token>/download'), (2, 3, 'redirect to the file', 1),
              (4, 3, 'follow redirect'), (3, 2, 'GET /public.php/dav/…'),
              (2, 3, 'file: 937,701 bytes', 1), (3, 4, 'file', 1),
              (2, 2, 'audit.log + access.log: peer\n203.0.113.22; conn.log: same bytes')], 6.8)


def evidence():
    fig, ax = canvas(7.3, 4.4, 110, 66)
    for y, t, s, c in ((54, 'audit.log', 'who did what to which file', 'blue'),
                       (39, 'MariaDB', 'user groups, file tags', 'blue'),
                       (20, 'access.log', 'address, bytes, request id', 'red'),
                       (5, 'conn.log', 'one record per connection', 'red')):
        box(ax, 1, y, 24, 10, t, s, c)
    box(ax, 33, 46, 19, 11, 'connector.py', '11 attributes\nper request', 'grey')
    box(ax, 33, 12, 19, 11, 'flows.py +\nzeekflows.py', '', 'grey')
    box(ax, 60, 46, 19, 11, 'Decision tree', 'θ* = 0.416, trained\non Kaggle only', 'green')
    box(ax, 60, 12, 19, 11, 'Network detector', '5 rules + Isolation\nForest', 'green')
    box(ax, 87, 29, 21, 12, 'Compare per\nepisode', '', 'yellow')
    box(ax, 87, 4, 21, 11, 'True labels', 'used only here', 'white', dashed=True)
    arrow(ax, (25, 59), (33, 53.5)); arrow(ax, (25, 45), (33, 50))
    arrow(ax, (25, 25), (33, 19.5)); arrow(ax, (25, 10), (33, 15.5))
    arrow(ax, (25, 41), (39, 23)); label(ax, 35.5, 32.5, 'file, owner, tags', 6.8)
    arrow(ax, (52, 51.5), (60, 51.5)); arrow(ax, (52, 17.5), (60, 17.5))
    arrow(ax, (79, 51.5), (91, 41)); arrow(ax, (79, 17.5), (91, 29)); arrow(ax, (99, 15), (99, 29), dashed=True)
    save(fig, 'evidence')


# ------------------------------------------------------------------ charts
def evasion():
    ev = pd.read_csv(METRICS / 'evasion.csv')
    names = {'change Through_MFA': 'MFA flag', 'change Through_pin': 'PIN flag', 'change Through_pwd': 'Password flag',
             'change File Operation': 'File operation', 'change External Destination': 'Destination (either value)',
             'change hour': 'Hour of day', 'scenario: send to an internal destination': 'Scenario: internal destination',
             'scenario: act in working hours (09-17)': 'Scenario: working hours',
             'scenario: working hours + internal destination': 'Scenario: working hours + internal'}
    ev = ev[ev.attack.isin(names)].set_index('attack').loc[list(names)][::-1]
    fig, ax = plt.subplots(figsize=(7.2, 3.3), layout='constrained')
    v, base = ev['recall after'], ev['recall before'].iloc[0]
    ax.barh([names[a] for a in ev.index], v, color=[NAVY if x < .3 else LIGHT for x in v], height=.68)
    for i, x in enumerate(v):
        ax.text(x - .012, i, f'{x:.3f}', va='center', ha='right', fontsize=8, color='white' if x < .3 else 'black')
    ax.axvline(base, color=ORANGE, ls='--', lw=1.1)
    ax.text(base + .008, 0, f'no change:\n{base:.3f}', color=ORANGE, fontsize=8, va='center')
    ax.set_xlim(0, 1)
    ax.set_xlabel('Recall on the 3,079 leakage events of the test set')
    save(fig, 'evasion')


def latency():
    r = pd.read_json(ROOT / 'reports/service/replay_log.jsonl', lines=True).e2e_latency_ms
    fig, ax = plt.subplots(figsize=(7.2, 2.6), layout='constrained')
    ax.hist(r.clip(upper=15), bins=60, color=LIGHT)
    top = ax.get_ylim()[1] * 1.12
    ax.set_ylim(0, top)
    for q, t, c in ((r.median(), 'median', NAVY), (r.quantile(.95), '95th percentile', ORANGE)):
        ax.axvline(q, color=c, ls='--', lw=1.1)
        ax.text(q + .12, top * .94, f'{t} {q:.1f} ms', color=c, fontsize=8)
    ax.set_xlabel('End-to-end time per event in ms (values above 15 are shown at 15)')
    ax.set_ylabel('Events')
    save(fig, 'latency')


KINDS = {'leak-night-bulk': 'Leak: two files at night, public links', 'leak-night-link': 'Leak: public link at night',
         'leak-office-link': 'Leak: public link in office hours', 'leak-internal-stage': 'Leak: share with an accomplice',
         'read-confidential': 'Normal: read a confidential file', 'share-confidential': 'Normal: share confidential internally',
         'rename-doc': 'Normal: rename a file', 'share-doc': 'Normal: share an ordinary file',
         'link-public-doc': 'Normal: public link, ordinary file', 'read-doc': 'Normal: read an ordinary file',
         'edit-doc': 'Normal: edit a file', 'new-doc': 'Normal: upload a file', 'temp-file': 'Normal: upload and delete'}


def day1():
    d = pd.read_csv(ROOT / 'reports/cloud/day1/by_kind.csv').set_index('kind').loc[list(KINDS)][::-1]
    fig, ax = plt.subplots(figsize=(7.2, 3.9), layout='constrained')
    ax.barh([KINDS[k] for k in d.index], d.alerted / d.actions, color=[NAVY if l else ORANGE for l in d.label], height=.68)
    for i, (a, n) in enumerate(zip(d.alerted, d.actions)):
        ax.text(a / n + .01, i, f'{a}/{n}', va='center', fontsize=8)
    ax.set_xlim(0, 1.1); ax.set_xticks([0, .25, .5, .75, 1])
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.set_xlabel('Share of actions that raised an alert')
    save(fig, 'day1')


def network():
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), layout='constrained', sharey=True)
    keys = [('tree', 'Tree\nalone'), ('network', 'Network\nalone'), ('combined', 'Either\nalerts'), ('both agree', 'Both\nagree')]
    for ax, run, t in zip(axes, ('net-eval', 'short-eval'), ('Quick test (100 episodes)', 'Live test (60 episodes)')):
        s = json.loads((ROOT / f'reports/cloud/{run}/network_summary.json').read_text())
        for j, (col, c, lab) in enumerate((('leak episodes caught', NAVY, 'leaks caught'),
                                           ('normal episodes alerted', ORANGE, 'normal episodes alerted'))):
            for i, (k, _) in enumerate(keys):
                a, n = map(int, s[k][col].split('/'))
                x = i + (j - .5) * .38
                ax.bar(x, a / n, .36, color=c, label=lab if i == 0 else None)
                ax.text(x, a / n + .015, f'{a}/{n}', ha='center', fontsize=7)
        ax.set_xticks(range(4), [n for _, n in keys])
        ax.set_title(t, fontsize=9, weight='bold')
        ax.set_ylim(0, 1.1); ax.set_yticks([0, .25, .5, .75, 1])
        ax.yaxis.set_major_formatter(PercentFormatter(1))
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc='outside lower center', ncols=2, frameon=False, fontsize=8)
    save(fig, 'network')


def hosts():
    """The part added for the employee computers (cloud/docker-compose.hosts.yml)."""
    fig, ax = canvas(7.3, 4.3, 110, 64.5)
    ax.add_patch(Rectangle((1, 21), 58, 41.5, fc='#EEF4FC', ec='#6C8EBF', lw=.8, zorder=0))
    ax.text(2.2, 60, 'office network 10.10.0.0/24', fontsize=7.8, weight='bold', color=NAVY, va='center')
    ax.add_patch(Rectangle((76, 21), 33, 41.5, fc='#FDF3F2', ec='#B85450', lw=.8, zorder=0))
    ax.text(77.2, 60, '“internet” 203.0.113.0/24', fontsize=7.8, weight='bold', color='#8A2E2A', va='center')
    box(ax, 4, 24, 30, 32, '', '', 'blue')
    ax.text(19, 53.3, 'Employee computer (10×)', ha='center', va='center', weight='bold', fontsize=8, zorder=5)
    label(ax, 19, 49.8, '10.10.0.101 to .110', bg=FILL['blue'][0])
    box(ax, 6, 38.5, 12.5, 8.5, 'Work', 'folders', 'white', fs=7.4)
    box(ax, 19.8, 38.5, 12.5, 8.5, 'USB', 'folder', 'white', fs=7.4)
    box(ax, 6, 26, 26.3, 8.5, 'File sensor', 'name, size, hash', 'yellow', fs=7.4)
    arrow(ax, (12.2, 38.5), (12.2, 34.5), dashed=True); arrow(ax, (26, 38.5), (26, 34.5), dashed=True)
    box(ax, 60, 45, 15, 11, 'Nextcloud', 'cloud server', 'green')
    box(ax, 60, 26, 15, 11, 'web-proxy', '10.10.0.20\nnginx', 'blue')
    arrow(ax, (34, 50.5), (60, 50.5), both=True); label(ax, 47, 52.8, 'download, upload', 6.8, '#EEF4FC')
    arrow(ax, (34, 31.5), (60, 31.5)); label(ax, 47, 33.8, 'web upload', 6.8, '#EEF4FC')
    box(ax, 87, 40, 20, 10, 'Partner portal', '.41, approved', 'red', fs=7.6)
    box(ax, 87, 25, 20, 10, 'File-sharing site', '.42, not approved', 'red', fs=7.6)
    arrow(ax, (75, 34), (87, 43)); arrow(ax, (75, 30), (87, 30))
    box(ax, 6, 3, 26.3, 10, 'Computer detector', 'rules H1 to H3', 'green', fs=7.6)
    box(ax, 54, 3, 27, 10, 'Network detector', 'R1 to R5, forest, new rule R6', 'green', fs=7.6)
    arrow(ax, (19, 26), (19, 13), dashed=True); label(ax, 19, 17.6, 'file records', 6.8)
    arrow(ax, (67.5, 26), (67.5, 13), dashed=True); label(ax, 67.5, 17.6, 'web.log', 6.8)
    save(fig, 'hosts')


def pilot():
    m = pd.read_csv(ROOT / 'reports/cloud/host-eval/host_metrics.csv', index_col=0)
    keys = [('server', 'Server\n(tree)'), ('network', 'Network'), ('computers', 'Computers'),
            ('server and network', 'Server and\nnetwork'), ('at least two of three', 'At least two\nof three')]
    fig, ax = plt.subplots(figsize=(7.2, 2.9), layout='constrained')
    for j, (hit, miss, c, lab) in enumerate((('TP', 'FN', NAVY, 'leaks caught'),
                                             ('FP', 'TN', ORANGE, 'normal episodes alerted'))):
        for i, (k, _) in enumerate(keys):
            a, n = int(m.loc[k, hit]), int(m.loc[k, hit] + m.loc[k, miss])
            x = i + (j - .5) * .38
            ax.bar(x, a / n, .36, color=c, label=lab if i == 0 else None)
            ax.text(x, a / n + .015, f'{a}/{n}', ha='center', fontsize=7.5)
    ax.set_xticks(range(len(keys)), [n for _, n in keys])
    ax.set_ylim(0, 1.1); ax.set_yticks([0, .25, .5, .75, 1])
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, loc='outside lower center', ncols=2, frameon=False, fontsize=8)
    save(fig, 'pilot')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (topology, flow_office, flow_outside, evidence, evasion, latency, day1, network, hosts, pilot):
        f()
    print('wrote', OUT)


if __name__ == '__main__':
    main()
