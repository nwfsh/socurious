## figures for docs/blog/directed-classifier.md, kept simple: one idea per chart, plain words on every axis
## fig1 where the labelled questions came from, fig2 does more labels help (cv on train),
## fig3 weird questions per 100 served (random test), fig4 directed questions blocked vs slipped through (test)
## the final model is the same one score_test.py trained (all of train, fixed seed), nothing is tuned here
##
## usage: PYTHONPATH=. python3 docs/blog/make_figures.py

from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from src.ml.directed import curves, logreg
from src.ml.directed.common import LABELS, TEST_PATH, TRAIN_PATH, read_jsonl
from src.ml.directed.curves import GRID, INK, MODEL_COLORS, MUTED, SERVE_THRESHOLD, _style
from src.ml.directed.nb import load_train
from src.ml.directed.score_rules import rules_predict

OUT = Path(__file__).parent / "img"
SURFACE = "#fcfcfb"
BLUE, ORANGE, AQUA = MODEL_COLORS
LABEL_COLORS = {"general": BLUE, "fixable": ORANGE, "unsalvageable": AQUA}
POOL_NAMES = {"random": "random sample", "enriched": "picked for group words", "targeted": "picked to look fixable"}


def save(fig, name):
    fig.patch.set_facecolor(SURFACE)
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=160)
    plt.close(fig)


def barh_style(ax, title, xlabel):
    _style(ax, title, xlabel)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)


def fig1_where_from():
    groups = [("train", "random"), ("train", "enriched"), ("train", "targeted"), ("test", "random"), ("test", "enriched")]
    rows = {"train": read_jsonl(TRAIN_PATH), "test": read_jsonl(TEST_PATH)}
    counts = {g: Counter(r["label"] for r in rows[g[0]] if r.get("pool") == g[1]) for g in groups}
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    y = np.arange(len(groups))[::-1]
    left = np.zeros(len(groups))
    for label in LABELS:
        n = np.array([counts[g][label] for g in groups])
        ax.barh(y, n, left=left, color=LABEL_COLORS[label], edgecolor=SURFACE, linewidth=2, label=label, height=0.62)
        for yi, l, v in zip(y, left, n):
            if v >= 12:
                ax.text(l + v / 2, yi, str(v), ha="center", va="center", fontsize=8, color="white")
        left += n
    ax.set_yticks(y, [f"{s}: {POOL_NAMES[p]}" for s, p in groups])
    barh_style(ax, "Random questions are mostly fine. The weird ones had to be hunted down", "questions I labelled")
    ax.set_ylim(-0.6, len(groups) - 0.4)
    ax.legend(loc="lower right", frameon=False, fontsize=9, ncol=3, bbox_to_anchor=(1, -0.42))
    save(fig, "fig1.png")


def fig2_more_labels(texts, labels):
    n, _, val = curves.by_train_size(logreg.build, texts, labels)["accuracy"]
    score = val.mean(axis=1)
    always = (np.array(labels) == "general").mean()
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    ax.plot(n, score * 100, color=BLUE, linewidth=2, marker="o", markersize=6)
    for x, s in zip(n, score):
        ax.annotate(f"{s:.0%}", (x, s * 100), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=9, color=INK)
    ax.axhline(always * 100, color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
    ax.annotate(f'always guessing "general": {always:.0%}', (n[-1], always * 100), xytext=(0, -12),
                textcoords="offset points", ha="right", fontsize=8, color=MUTED)
    _style(ax, "More labels, better guesses: % of unseen questions labelled right", "questions it learned from")
    ax.set_ylim(50, 100)
    ax.set_xticks(n, [str(int(x)) for x in n])
    save(fig, "fig2.png")


def served_weird(is_general, served):
    return 100 * (~is_general[served]).mean(), served[is_general].mean()


def fig3_weird_per_100(model, test):
    rows = [r for r in test if r.get("pool") == "random"]
    is_general = np.array([r["label"] == "general" for r in rows])
    x = [r["text"] for r in rows]
    p_general = model.predict_proba(x)[:, list(model.classes_).index("general")]
    options = {
        "dummy: serve everything": np.ones(len(rows), bool),
        "before: my regex rules": np.array([rules_predict(t) == "general" for t in x]),
        "after: the model": p_general >= SERVE_THRESHOLD,
    }
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    y = np.arange(len(options))[::-1]
    for yi, (name, served) in zip(y, options.items()):
        weird, kept = served_weird(is_general, served)
        ax.barh(yi, weird, color=BLUE if name.startswith("after") else MUTED, height=0.55)
        ax.text(weird + 0.4, yi, f"{weird:.0f} weird   (keeps {kept:.0%} of good questions)", va="center", fontsize=9, color=INK)
    ax.set_yticks(y, list(options))
    barh_style(ax, "Weird questions per 100 shown, on a random sample of 150", "weird questions per 100 shown")
    ax.set_xlim(0, 46)
    ax.set_ylim(-0.6, len(options) - 0.4)
    save(fig, "fig3.png")


def fig4_blocked(model, test):
    groups = [("random", "fixable"), ("random", "unsalvageable"), ("enriched", "fixable"), ("enriched", "unsalvageable")]
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    y = np.arange(len(groups))[::-1]
    for yi, (pool, label) in zip(y, groups):
        x = [r["text"] for r in test if r.get("pool") == pool and r["label"] == label]
        p_general = model.predict_proba(x)[:, list(model.classes_).index("general")]
        slipped = int((p_general >= SERVE_THRESHOLD).sum())
        blocked = len(x) - slipped
        ax.barh(yi, blocked, color=BLUE, height=0.6, edgecolor=SURFACE, linewidth=2)
        ax.barh(yi, slipped, left=blocked, color=ORANGE, height=0.6, edgecolor=SURFACE, linewidth=2)
        ax.text(blocked / 2, yi, f"{blocked} blocked", ha="center", va="center", fontsize=8, color="white")
        ax.text(blocked + slipped / 2, yi, str(slipped), ha="center", va="center", fontsize=8, color="white")
    ax.set_yticks(y, [f"{'random sample' if p == 'random' else 'has group words'}: {l}" for p, l in groups])
    barh_style(ax, "Directed questions the model blocked (blue) vs let into the feed (orange)", "directed questions in the test set")
    ax.set_ylim(-0.6, len(groups) - 0.4)
    save(fig, "fig4.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    texts, labels = load_train()
    test = [r for r in read_jsonl(TEST_PATH) if r["label"] in LABELS]
    model = logreg.build().fit(texts, labels)
    fig1_where_from()
    fig2_more_labels(texts, labels)
    fig3_weird_per_100(model, test)
    fig4_blocked(model, test)
    print(f"wrote {sorted(p.name for p in OUT.glob('fig*.png'))}")
