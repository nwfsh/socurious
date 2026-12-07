## overfitting check: training vs validation scores, same 5-fold cv as every model
## big gap between the two lines = memorising train instead of learning
## + PR curve for "general": how clean the served feed is (precision) vs how many good questions are kept (recall)

import matplotlib.pyplot as plt
import numpy as np
from sklearn.base import clone
from sklearn.metrics import accuracy_score, average_precision_score, f1_score, precision_recall_curve
from sklearn.model_selection import StratifiedKFold, cross_val_predict, learning_curve

from src.ml.directed.nb import CV

TRAIN_COLOR, VAL_COLOR = "#2a78d6", "#eb6834"  # dataviz categorical slots 1 + 2, colourblind checked
MODEL_COLORS = ["#2a78d6", "#eb6834", "#1baf7a"]  # slots 1-3, colourblind checked. aqua is low contrast, so every line gets a direct label
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
SERVE_THRESHOLD = 0.8  # serve a question only if P(general) >= this. chosen on train cv 2026-12-04, ADR 012


def dummy_scores(labels):
    """what "always say general" scores, anything near these lines isnt learning"""
    labels = np.array(labels)
    always = np.full(len(labels), "general", dtype=object)
    return {m: fn(labels, always) for m, fn in METRICS.items()}
METRICS = {"accuracy": accuracy_score, "macro f1": lambda t, p: f1_score(t, p, average="macro")}


def by_train_size(build, texts, labels, sizes=np.linspace(0.2, 1.0, 5)):
    """learning curve: score as the model sees more training rows"""
    out = {}
    for name, scoring in [("accuracy", "accuracy"), ("macro f1", "f1_macro")]:
        n, tr, va = learning_curve(build(), texts, labels, cv=CV, train_sizes=sizes, scoring=scoring)
        out[name] = (n, tr, va)
    return out


def by_rounds(build, texts, labels, max_iter=300):
    """boosting only: score after each tree is added, averaged over the cv folds"""
    texts, labels = np.array(texts, dtype=object), np.array(labels)
    scores = {m: {"train": [], "val": []} for m in METRICS}
    for tr, va in CV.split(texts, labels):
        model = clone(build(max_iter=max_iter)).fit(texts[tr], labels[tr])
        prep, clf = model[:-1], model[-1]
        x_tr, x_va = prep.transform(texts[tr]), prep.transform(texts[va])
        for split, x, y in [("train", x_tr, labels[tr]), ("val", x_va, labels[va])]:
            staged = list(clf.staged_predict(x))
            for m, fn in METRICS.items():
                scores[m][split].append([fn(y, p) for p in staged])
    rounds = np.arange(1, max_iter + 1)
    # transpose to (rounds, folds), same shape learning_curve gives
    return {m: (rounds, np.array(s["train"]).T, np.array(s["val"]).T) for m, s in scores.items()}


def _style(ax, title, xlabel):
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylim(0, 1.02)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9)


def _line(ax, x, folds, color, label):
    mean, std = folds.mean(axis=1), folds.std(axis=1)  # folds is (len(x), n_folds)
    ax.fill_between(x, mean - std, mean + std, color=color, alpha=0.12, linewidth=0)
    ax.plot(x, mean, color=color, linewidth=2, marker="o" if len(x) <= 10 else None, markersize=5)
    # direct label at the line end, text in ink, the coloured line carries identity
    ax.annotate(f"{label} {mean[-1]:.2f}", (x[-1], mean[-1]), xytext=(6, 0), textcoords="offset points",
                va="center", fontsize=9, color=INK)
    return mean


def plot(curves, xlabel, suptitle, labels):
    dummy = dummy_scores(labels)
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    for ax, (metric, (x, tr, va)) in zip(axes, curves.items()):
        ax.axhline(dummy[metric], color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
        ax.annotate("always general", (x[-1], dummy[metric]), xytext=(0, -11), textcoords="offset points",
                    ha="right", fontsize=8, color=MUTED)
        t = _line(ax, x, tr, TRAIN_COLOR, "train")
        v = _line(ax, x, va, VAL_COLOR, "validation")
        _style(ax, f"{metric}  (gap at end: {t[-1] - v[-1]:.2f})", xlabel)
        ax.set_xlim(x[0], x[-1] + (x[-1] - x[0]) * 0.28)  # room for the end labels
        ax.set_xticks([t for t in ax.get_xticks() if x[0] <= t <= x[-1]])  # no ticks past the data
    axes[0].legend(handles=[plt.Line2D([], [], color=TRAIN_COLOR, lw=2, label="train"),
                            plt.Line2D([], [], color=VAL_COLOR, lw=2, label="validation")],
                   loc="lower left", frameon=False, fontsize=9)
    fig.suptitle(suptitle, x=0.01, ha="left", fontsize=12, color=INK)
    fig.patch.set_facecolor("#fcfcfb")
    fig.tight_layout()
    return fig


def general_probs(build, texts, labels, seed):
    """cv P(general) for every train question, each one predicted by a model that never saw it"""
    cv = StratifiedKFold(5, shuffle=True, random_state=seed)
    model = build()
    probs = cross_val_predict(model, texts, labels, cv=cv, method="predict_proba")
    return probs[:, sorted(set(labels)).index("general")]


def pr_summary(models, texts, labels, seeds=(42, 1, 2), threshold=SERVE_THRESHOLD):
    """per model, averaged over 3 shuffles: AP, plus precision/recall of general when serving at the threshold"""
    is_general = np.array(labels) == "general"
    rows = []
    for name, build in models.items():
        ap, prec, rec = [], [], []
        for s in seeds:
            p = general_probs(build, texts, labels, s)
            served = p >= threshold
            ap.append(average_precision_score(is_general, p))
            prec.append(is_general[served].mean())
            rec.append(served[is_general].mean())
        rows.append({"model": name, "AP": np.mean(ap), "AP spread": np.std(ap),
                     f"general precision @ {threshold}": np.mean(prec), f"good kept @ {threshold}": np.mean(rec)})
    return rows


def plot_pr(models, texts, labels, seed=42, threshold=SERVE_THRESHOLD, probs=None, note="this split", title=None):
    """PR curve for general, one line per model (seed 42 folds). dot = the serving threshold
    probs = {model name: P(general)} already worked out (eg on test), skips the cv"""
    is_general = np.array(labels) == "general"
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    base = is_general.mean()
    ax.axhline(base, color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
    ax.annotate(f"no skill ({base:.2f})", (0.5, base), xytext=(0, 4), textcoords="offset points", ha="center", fontsize=8, color=MUTED)
    for (name, build), color in zip(models.items(), MODEL_COLORS):
        p = probs[name] if probs is not None else general_probs(build, texts, labels, seed)
        precision, recall, thresholds = precision_recall_curve(is_general, p)
        ax.plot(recall, precision, color=color, linewidth=2, label=f"{name} (AP {average_precision_score(is_general, p):.3f}, {note})")
        i = np.searchsorted(thresholds, threshold)  # first threshold >= the serving threshold
        ax.plot(recall[i], precision[i], "o", color=color, markersize=8, markeredgecolor="#fcfcfb", markeredgewidth=2)
    _style(ax, title or f"Precision vs recall for general  (dots: serve if P(general) >= {threshold})", "recall: share of good questions kept")
    ax.set_ylabel("precision: share of served that are truly general", color=MUTED)
    ax.set_ylim(base - 0.05, 1.01)
    ax.set_xlim(0, 1.01)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 0.12), frameon=False, fontsize=9)
    fig.patch.set_facecolor("#fcfcfb")
    fig.tight_layout()
    return fig
