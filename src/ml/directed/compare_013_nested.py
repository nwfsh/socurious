## ADR 013, fair rerun (2026-12-21): every contender gets the SAME tuning budget
## nested cv: the inner 3-fold grid picks C and L1/L2 using only the outer fold's training part,
## the outer 5-fold (x3 shuffles) scores it on questions the tuning never saw
## fixes the first run's unfairness: the baseline had months of tuning, embeddings got one default + a different penalty
## TRAIN ONLY, test not opened. rarity dropped after the first run, so only words vs meaning vs both
## results saved to data/directed/adr013_nested.json
##
## usage: python3 -m src.ml.directed.compare_013_nested

import json
from collections import Counter

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_fscore_support
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import FeatureUnion, make_pipeline

from src.ml.directed.common import DATA_DIR, LABELS, is_enriched
from src.ml.directed.curves import SERVE_THRESHOLD
from src.ml.directed.features import make_vectorizer
from src.ml.directed.nb import load_train
from src.ml.directed.rarity import Embeddings, embed

RESULTS_PATH = DATA_DIR / "adr013_nested.json"
SEEDS = (42, 1, 2)
GRID = {"logisticregression__C": [0.1, 1.0, 10.0], "logisticregression__l1_ratio": [0.0, 1.0]}  # l1_ratio 0 = L2, 1 = L1


def lr():
    return LogisticRegression(solver="saga", max_iter=5000, random_state=42)


CONTENDERS = {
    "A words": lambda: make_pipeline(make_vectorizer(), lr()),
    "C meaning": lambda: make_pipeline(Embeddings(), lr()),
    "D words + meaning": lambda: make_pipeline(FeatureUnion([("text", make_vectorizer()), ("emb", Embeddings())]), lr()),
}


def nested_probs(build, texts, labels, seed):
    """outer fold predictions, each from a model tuned only on that fold's training part"""
    texts, labels = np.array(texts, dtype=object), np.array(labels)
    probs = np.zeros((len(texts), len(LABELS)))
    picks = []
    for tr, va in StratifiedKFold(5, shuffle=True, random_state=seed).split(texts, labels):
        search = GridSearchCV(build(), GRID, cv=StratifiedKFold(3, shuffle=True, random_state=seed),
                              scoring="f1_macro", n_jobs=-1)
        search.fit(list(texts[tr]), labels[tr])
        cols = list(search.best_estimator_.classes_)
        probs[va] = search.predict_proba(list(texts[va]))[:, [cols.index(l) for l in LABELS]]
        p = search.best_params_
        picks.append(f"C={p['logisticregression__C']} {'L1' if p['logisticregression__l1_ratio'] == 1.0 else 'L2'}")
    return probs, picks


def evaluate(build, texts, labels):
    y = np.array(labels)
    is_general = y == "general"
    blind = ~is_general & ~np.array([is_enriched(t) for t in texts])
    runs, picks = [], []
    for seed in SEEDS:
        probs, p = nested_probs(build, texts, labels, seed)
        picks += p
        pred = np.array(LABELS)[probs.argmax(1)]
        p_general = probs[:, LABELS.index("general")]
        served = p_general >= SERVE_THRESHOLD
        prec, rec, f, _ = precision_recall_fscore_support(y, pred, labels=LABELS, zero_division=0)
        run = {"general P @0.8": is_general[served].mean(), "good kept @0.8": served[is_general].mean(),
               "weird per 100 served": 100 * (~is_general[served]).mean(),
               "AP general": average_precision_score(is_general, p_general), "macro f1": f.mean(),
               "blind spot blocked": (~served[blind]).mean()}
        for i, l in enumerate(LABELS):
            run[f"{l} P"], run[f"{l} R"] = prec[i], rec[i]
        runs.append(run)
    out = {k: float(np.mean([r[k] for r in runs])) for k in runs[0]}
    out["macro f1 spread"] = float(np.std([r["macro f1"] for r in runs]))
    out["blind spot n"] = int(blind.sum())
    out["tuning picks"] = dict(Counter(picks))
    return out


def main():
    texts, labels = load_train()
    embed(texts)
    results = {}
    for name, build in CONTENDERS.items():
        s = evaluate(build, texts, labels)
        results[name] = s
        print(f"{name:18} genP@.8 {s['general P @0.8']:.3f}  kept {s['good kept @0.8']:.2f}  weird/100 {s['weird per 100 served']:4.1f}  "
              f"AP {s['AP general']:.3f}  fixP {s['fixable P']:.2f} fixR {s['fixable R']:.2f}  "
              f"unsP {s['unsalvageable P']:.2f} unsR {s['unsalvageable R']:.2f}  mF1 {s['macro f1']:.3f}±{s['macro f1 spread']:.3f}  "
              f"blind {s['blind spot blocked']:.2f} (of {s['blind spot n']})  picks {s['tuning picks']}")
    RESULTS_PATH.write_text(json.dumps(results, indent=2))
    print(f"saved {RESULTS_PATH}")


if __name__ == "__main__":
    main()
