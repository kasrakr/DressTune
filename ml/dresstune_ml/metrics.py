import numpy as np


def prf(tp, fp, fn):
    p = tp / np.maximum(tp + fp, 1)
    r = tp / np.maximum(tp + fn, 1)
    return p, r, 2 * p * r / np.maximum(p + r, 1e-12)


def confusion(truth, pred, n):
    m = np.zeros((n, n), dtype=int)
    np.add.at(m, (truth, pred), 1)
    return m


def category_report(truth, pred, names):
    m = confusion(truth, pred, len(names))
    tp = np.diag(m)
    p, r, f = prf(tp, m.sum(0) - tp, m.sum(1) - tp)
    support = m.sum(1)
    return {"accuracy": float(tp.sum() / max(m.sum(), 1)), "macro_f1": float(f[support > 0].mean()) if support.any() else 0.0,
            "per_class": [{"name": n, "precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "support": int(support[i])}
                          for i, n in enumerate(names)], "confusion_matrix": m.tolist()}


def average_precision(truth, score):
    if truth.sum() == 0:
        return None
    hit = truth[np.argsort(-score, kind="stable")]
    return float((np.cumsum(hit) / np.arange(1, len(hit) + 1) * hit).sum() / hit.sum())


def best_thresholds(truth, score):
    """Per-attribute threshold with the best F1. Tune on dev data only."""
    grid = np.linspace(0.05, 0.95, 19)
    f = np.stack([prf(((score >= t) & (truth == 1)).sum(0), ((score >= t) & (truth == 0)).sum(0),
                      ((score < t) & (truth == 1)).sum(0))[2] for t in grid])
    return np.where(truth.sum(0) > 0, grid[f.argmax(0)], 0.5)


def attribute_report(truth, score, thresholds, names):
    pred = score >= thresholds
    p, r, f = prf((pred & (truth == 1)).sum(0), (pred & (truth == 0)).sum(0), (~pred & (truth == 1)).sum(0))
    rows = [{"name": n, "precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "ap": average_precision(truth[:, i], score[:, i]),
             "support": int(truth[:, i].sum()), "threshold": float(thresholds[i])} for i, n in enumerate(names)]
    seen = [x for x in rows if x["support"]]
    return {"macro_f1": float(np.mean([x["f1"] for x in seen])) if seen else 0.0,
            "mean_ap": float(np.mean([x["ap"] for x in seen])) if seen else 0.0, "per_class": rows}
