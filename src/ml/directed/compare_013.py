## ADR 013 bake-off: does word rarity (Zipf / IDF) or meaning (sentence embeddings) fix the no-group-word blind spot?
## TRAIN ONLY. repeated 5-fold cv (3 shuffles), same as ADR 012. test.jsonl is not opened here
## every fitted piece (vocab, IDF) is inside the pipeline, so it's refit on each fold's training part
## results saved to data/directed/adr013_cv.json
##
## usage: python3 -m src.ml.directed.compare_013

import json

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import FeatureUnion, make_pipeline

from src.ml.directed import logreg
from src.ml.directed.common import DATA_DIR, LABELS, is_enriched
from src.ml.directed.curves import SERVE_THRESHOLD
from src.ml.directed.features import make_vectorizer
from src.ml.directed.nb import load_train
from src.ml.directed.rarity import Embeddings, IDFRarity, embed, make_zipf_vectorizer

RESULTS_PATH = DATA_DIR / "adr013_cv.json"
SEEDS = (42, 1, 2)


def l1():
    # same settings as logreg.py, so A vs B only differs by the new feature
    return LogisticRegression(l1_ratio=1.0, solver="saga", C=1.0, max_iter=5000, random_state=42)


def l2():
    # embeddings are 384 dense numbers that all carry a bit of meaning, so L2 (keep all, shrink) instead of L1 (zero most)
    return LogisticRegression(C=1.0, max_iter=5000, random_state=42)


def sparse_part(rarity):
    """the text features for D, with whichever rarity feature won B"""
    if rarity == "zipf":
        return make_zipf_vectorizer()
    return FeatureUnion([("text", make_vectorizer()), ("idf", IDFRarity())])


CONTENDERS = {
    "A current": logreg.build,
    "B1 + zipf": lambda: make_pipeline(make_zipf_vectorizer(), l1()),
    "B2 + idf": lambda: make_pipeline(FeatureUnion([("text", make_vectorizer()), ("idf", IDFRarity())]), l1()),
    "C embeddings": lambda: make_pipeline(Embeddings(), l2()),
}


def evaluate(build, texts, labels):
    y = np.array(labels)
    is_general = y == "general"
    blind = ~is_general & ~np.array([is_enriched(t) for t in texts])  # directed with no group word: the blind spot
    runs = []
    for seed in SEEDS:
        cv = StratifiedKFold(5, shuffle=True, random_state=seed)
        model = build()
        probs = cross_val_predict(model, texts, labels, cv=cv, method="predict_proba")
        classes = sorted(set(labels))
        pred = np.array(classes)[probs.argmax(1)]
        p_general = probs[:, classes.index("general")]
        served = p_general >= SERVE_THRESHOLD
        p, r, f, _ = precision_recall_fscore_support(y, pred, labels=LABELS, zero_division=0)
        run = {"general P @0.8": is_general[served].mean(), "good kept @0.8": served[is_general].mean(),
               "weird per 100 served": 100 * (~is_general[served]).mean(),
               "AP general": average_precision_score(is_general, p_general), "macro f1": f.mean(),
               "blind spot blocked": (~served[blind]).mean()}
        for i, l in enumerate(LABELS):
            run[f"{l} P"], run[f"{l} R"] = p[i], r[i]
        runs.append(run)
    out = {k: float(np.mean([run[k] for run in runs])) for k in runs[0]}
    out["macro f1 spread"] = float(np.std([run["macro f1"] for run in runs]))
    out["blind spot n"] = int(blind.sum())
    return out


def show(name, s):
    print(f"{name:16} genP@.8 {s['general P @0.8']:.3f}  kept {s['good kept @0.8']:.2f}  weird/100 {s['weird per 100 served']:4.1f}  "
          f"AP {s['AP general']:.3f}  fixP {s['fixable P']:.2f} fixR {s['fixable R']:.2f}  "
          f"unsP {s['unsalvageable P']:.2f} unsR {s['unsalvageable R']:.2f}  mF1 {s['macro f1']:.3f}±{s['macro f1 spread']:.3f}  "
          f"blind spot blocked {s['blind spot blocked']:.2f} (of {s['blind spot n']})")


def main():
    texts, labels = load_train()
    embed(texts)  # encode once up front, pretrained so no fitting, then every fold reuses the cache
    results = {}
    for name, build in CONTENDERS.items():
        results[name] = evaluate(build, texts, labels)
        show(name, results[name])

    best = "zipf" if results["B1 + zipf"]["general P @0.8"] >= results["B2 + idf"]["general P @0.8"] else "idf"
    name = f"D emb + {best}"
    results[name] = evaluate(lambda: make_pipeline(FeatureUnion([("sparse", sparse_part(best)), ("emb", Embeddings())]), l2()),
                             texts, labels)
    show(name, results[name])

    RESULTS_PATH.write_text(json.dumps(results, indent=2))
    print(f"saved {RESULTS_PATH}")


if __name__ == "__main__":
    main()
