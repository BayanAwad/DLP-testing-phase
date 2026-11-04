"""Evasion test (Algorithm 2, step 20).

Take the true-leakage test events, let an attacker change ONE attribute they
control to whichever value lowers the risk score most, re-score at θ*, and
report how much recall drops. Nothing is fitted here; the test set is only scored.
"""
import numpy as np
import pandas as pd

from .data import HOUR

# what an insider can cheaply change about how they exfiltrate data:
# how they log in, which operation they use, and when they act.
# Confidential access/transfer and the external destination define the leak itself.
CONTROLLABLE = ['Through_pwd', 'Through_pin', 'Through_MFA', 'File Operation', HOUR]


def attribute_domain(X, col):
    return list(range(24)) if col == HOUR else sorted(X[col].dropna().unique())


def min_score_over(pipe, X, col, values):
    """Per event, the lowest score reachable by setting `col` to any value."""
    best = np.full(len(X), np.inf)
    for v in values:
        Xm = X.copy()
        Xm[col] = v
        best = np.minimum(best, pipe.predict_proba(Xm)[:, 1])
    return best


def evasion_test(pipe, theta, X_te, y_te, cols, controllable=CONTROLLABLE):
    X_leak = X_te.loc[np.asarray(y_te) == 1, cols]
    base = pipe.predict_proba(X_leak)[:, 1]
    caught = base >= theta
    r0 = caught.mean()
    rows, overall = [], np.full(len(X_leak), np.inf)
    for col in controllable:
        s = min_score_over(pipe, X_leak, col, attribute_domain(X_te, col))
        overall = np.minimum(overall, s)
        r = (s >= theta).mean()
        rows.append({'attack': f'change {col}', 'recall before': r0, 'recall after': r,
                     'recall drop': r0 - r, 'caught events evaded': ((s < theta) & caught).sum() / caught.sum()})
    r = (overall >= theta).mean()
    rows.append({'attack': 'best single change', 'recall before': r0, 'recall after': r,
                 'recall drop': r0 - r, 'caught events evaded': ((overall < theta) & caught).sum() / caught.sum()})
    return pd.DataFrame(rows).round(4)
