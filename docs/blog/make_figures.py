## figures for docs/blog/directed-classifier.md
## fig1 labels by pool, fig2 logreg learning curve (cv on train), fig3 directed precision/recall per contender (test),
## fig4 logreg confusion matrix (test). numbered in the order they appear in the post
## the final models are the same ones score_test.py trained (all of train, fixed seeds), nothing is tuned here
##
## usage: python3 -m docs.blog.make_figures   (or PYTHONPATH=. python3 docs/blog/make_figures.py)

from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import confusion_matrix, precision_score, recall_score

from src.ml.directed import boost, curves, logreg
from src.ml.directed.common import LABELS, TEST_PATH, TRAIN_PATH, read_jsonl
from src.ml.directed.curves import GRID, INK, MODEL_COLORS, MUTED, _style
from src.ml.directed.nb import build as nb_build, load_train
from src.ml.directed.score_rules import rules_predict

OUT = Path(__file__).parent / "img"
SURFACE = "#fcfcfb"
LABEL_COLORS = dict(zip(LABELS, MODEL_COLORS))  # general blue, fixable orange, unsalvageable aqua
TEST_SETS = [("primary test: 150 random", "random"), ("challenge test: 85 enriched", "enriched")]


def save(fig, name):
    fig.patch.set_facecolor(SURFACE)
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=160)
    plt.close(fig)


def fig1_labels_by_pool():
    groups = [("train", "random"), ("train", "enriched"), ("train", "targeted"), ("test", "random"), ("test", "enriched")]
    rows = {"train": read_jsonl(TRAIN_PATH), "test": read_jsonl(TEST_PATH)}
    counts = {g: Counter(r["label"] for r in rows[g[0]] if r.get("pool") == g[1]) for g in groups}
    fig, ax = plt.subplots(figsize=(8, 3.6))
    y = np.arange(len(groups))[::-1]
    left = np.zeros(len(groups))
    for label in LABELS:
        n = np.array([counts[g][label] for g in groups])
        ax.barh(y, n, left=left, color=LABEL_COLORS[label], edgecolor=SURFACE, linewidth=2, label=label, height=0.62)
        for yi, l, v in zip(y, left, n):
            if v >= 12:
                ax.text(l + v / 2, yi, str(v), ha="center", va="center", fontsize=8, color="white")
        left += n
    for yi, total in zip(y, left):
        ax.text(total + 4, yi, f"{int(total)}", va="center", fontsize=9, color=INK)
    ax.set_yticks(y, [f"{s} / {p}" for s, p in groups])
    _style(ax, "Labels by pool: random questions are mostly general", "questions labelled")
    ax.set_ylim(-0.6, len(groups) - 0.4)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right", frameon=False, fontsize=9, ncol=3, bbox_to_anchor=(1, -0.42))
    save(fig, "fig1.png")


def fit_models(texts, labels):
    builds = {"naive bayes": nb_build, "L1 logreg": logreg.build, "boosting": boost.build}
    return {name: b().fit(texts, labels) for name, b in builds.items()}


def fig3_directed_pr(models, test):
    names = ["old rules"] + list(models)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for ax, (title, pool) in zip(axes, TEST_SETS):
        rows = [r for r in test if r.get("pool") == pool]
        truth = np.array([r["label"] != "general" for r in rows])
        preds = {"old rules": np.array([rules_predict(r["text"]) == "directed" for r in rows])}
        preds.update({n: m.predict([r["text"] for r in rows]) != "general" for n, m in models.items()})
        x = np.arange(len(names))
        for k, (metric, fn, color) in enumerate([("precision", precision_score, MODEL_COLORS[0]), ("recall", recall_score, MODEL_COLORS[1])]):
            vals = [fn(truth, preds[n], zero_division=0) for n in names]
            ax.bar(x + (k - 0.5) * 0.36, vals, width=0.34, color=color, edgecolor=SURFACE, linewidth=2, label=metric)
            for xi, v in zip(x, vals):
                ax.text(xi + (k - 0.5) * 0.36, v + 0.02, f"{v:.2f}", ha="center", fontsize=8, color=INK)
        _style(ax, f"{title} ({truth.sum()} directed)", "")
        ax.set_xticks(x, names, fontsize=9)
    axes[0].set_ylabel("directed (fixable + unsalvageable)", color=MUTED)
    axes[0].legend(loc="upper left", frameon=False, fontsize=9)
    save(fig, "fig3.png")


def fig4_confusion(model, test):
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.9))
    for ax, (title, pool) in zip(axes, TEST_SETS):
        rows = [r for r in test if r.get("pool") == pool]
        cm = confusion_matrix([r["label"] for r in rows], model.predict([r["text"] for r in rows]), labels=LABELS)
        ax.imshow(cm, cmap="Blues", vmin=0, vmax=cm.max() * 1.15)
        for i in range(3):
            for j in range(3):
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=11,
                        color="white" if cm[i, j] > cm.max() * 0.55 else INK)
        ax.set_xticks(range(3), LABELS, fontsize=9, color=MUTED)
        ax.set_yticks(range(3), LABELS, fontsize=9, color=MUTED)
        ax.set_xlabel("logreg said", color=MUTED)
        ax.set_ylabel("my label", color=MUTED)
        ax.set_title(title, loc="left", fontsize=11, color=INK)
        for s in ax.spines.values():
            s.set_visible(False)
    save(fig, "fig4.png")


def fig2_learning_curve(texts, labels):
    fig = curves.plot(curves.by_train_size(logreg.build, texts, labels), "training questions",
                      "L1 logreg learning curve (5-fold CV on train)", labels)
    save(fig, "fig2.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    texts, labels = load_train()
    test = [r for r in read_jsonl(TEST_PATH) if r["label"] in LABELS]
    models = fit_models(texts, labels)
    fig1_labels_by_pool()
    fig2_learning_curve(texts, labels)
    fig3_directed_pr(models, test)
    fig4_confusion(models["L1 logreg"], test)
    print(f"wrote {sorted(p.name for p in OUT.glob('fig*.png'))}")
