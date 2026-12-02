## overfitting check: training vs validation scores, same 5-fold cv as every model
## big gap between the two lines = memorising train instead of learning

import matplotlib.pyplot as plt
import numpy as np
from sklearn.base import clone
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import learning_curve

from src.ml.directed.nb import CV

TRAIN_COLOR, VAL_COLOR = "#2a78d6", "#eb6834"  # dataviz categorical slots 1 + 2, colourblind checked
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
# what "always say general" scores on train, anything near these lines isnt learning
DUMMY = {"accuracy": 0.68, "macro f1": 0.27}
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


def plot(curves, xlabel, suptitle):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    for ax, (metric, (x, tr, va)) in zip(axes, curves.items()):
        ax.axhline(DUMMY[metric], color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
        ax.annotate("always general", (x[-1], DUMMY[metric]), xytext=(0, -11), textcoords="offset points",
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
