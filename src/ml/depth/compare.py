## ADR 016 bake-off: which model puts questions in the level u would, on the train part of the 300 labelled questions
## same fair setup as ADR 014: nested cv, every trained contender gets a tuning grid
##   inner 3-fold grid picks the settings using only the outer fold's training part (scored on accuracy)
##   outer 5-fold (x3 shuffles) scores it on questions the tuning never saw
## everything fit on data (cut-offs, scaler) is refit inside each fold by the pipeline. embeddings are pretrained
## the llm contenders aren't trained, so their cached ratings (llm.py) are scored on the same train questions
## the locked test questions (split "test" in pool.jsonl) are never touched here, only by score_test.py at the end
## headline: accuracy, and far misses (Surface put in Abyss or the reverse), the mistake that hurts most
## other embeddings and emotion scores live in features.py. the llm ratings are also tried as an extra feature next to
## mpnet (they're not fit on our labels, so that's still fair)
## then every model against every other: how often they agree, and whether each is really worse than the best or
## just noise (paired bootstrap on macro F1, same questions resampled for both)
## results saved to data/depth/compare.json, with every out-of-fold prediction
##
## usage: python3 -m src.ml.depth.compare   (run llm.py for each model first)

import json
from collections import Counter

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, cohen_kappa_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVC

from src.ml.common import read_jsonl
from src.ml.depth.common import DATA_DIR, POOL_PATH, LABELS_PATH, LEVELS
from src.ml.depth.llm import RATINGS_PATH, MODELS, GUIDE_PATH, quoted, norm
from src.ml.depth.features import Embed, Emotions, encode, emotions
from src.ml.directed.rarity import Embeddings, embed

RESULTS_PATH = DATA_DIR / "compare.json"
SEEDS = (42, 1, 2)
LR_GRID = {"logisticregression__C": [0.1, 1.0, 10.0]}
SVM_GRID = {"svc__C": [1.0, 10.0, 100.0]}
SHORT = ("S", "DD", "A")
BOOT = 2000
KNN_GRID = {"kneighborsclassifier__n_neighbors": [5, 15, 30]}


class Cutoffs(BaseEstimator, ClassifierMixin):
    """the old pretrained score cut into three levels, with the two cut-offs picked on the training part:
    the pair with the best accuracy (ties: fewer far misses)"""

    def fit(self, X, y):
        s, y = np.asarray(X, dtype=float).ravel(), np.asarray(y)
        cands = np.unique(np.quantile(s, np.linspace(0, 1, 41)))
        best = None
        for i, a in enumerate(cands):
            for b in cands[i:]:
                p = np.digitize(s, [a, b], right=True)
                key = ((p == y).mean(), -(np.abs(p - y) == 2).mean())
                if best is None or key > best[0]:
                    best = (key, a, b)
        _, self.low_, self.high_ = best
        self.classes_ = np.array([0, 1, 2])
        return self

    def predict(self, X):
        return np.digitize(np.asarray(X, dtype=float).ravel(), [self.low_, self.high_], right=True)


def emb():
    return ColumnTransformer([("emb", Embeddings(), "text")])


def emb_score():
    return ColumnTransformer([("emb", Embeddings(), "text"), ("score", StandardScaler(), ["old_score"])])


def emb_as(name):
    return ColumnTransformer([("emb", Embed(name), "text")])


def emo():
    return ColumnTransformer([("emo", make_pipeline(Emotions(), StandardScaler()), "text")])


def emb_emo():
    return ColumnTransformer([("emb", Embeddings(), "text"), ("emo", make_pipeline(Emotions(), StandardScaler()), "text")])


def emb_llm(name, llms):
    """embeddings plus the llm's level for the question, one-hot"""
    return ColumnTransformer([("emb", Embed(name), "text"), ("llm", OneHotEncoder(handle_unknown="ignore"), list(llms))])


def lr():
    return LogisticRegression(max_iter=5000, random_state=42)


## (build, grid). a grid of None = nothing to tune, just fit
CONTENDERS = {
    "most common level": (lambda: make_pipeline(ColumnTransformer([("s", "passthrough", ["old_score"])]), DummyClassifier()), None),
    "old score, new cut-offs": (lambda: make_pipeline(ColumnTransformer([("s", "passthrough", ["old_score"])]), Cutoffs()), None),
    "embeddings -> logreg": (lambda: make_pipeline(emb(), lr()), LR_GRID),
    "embeddings + old score -> logreg": (lambda: make_pipeline(emb_score(), lr()), LR_GRID),
    "embeddings -> RBF SVM": (lambda: make_pipeline(emb(), SVC(kernel="rbf")), SVM_GRID),
    "embeddings -> kNN": (lambda: make_pipeline(emb(), KNeighborsClassifier(weights="distance")), KNN_GRID),
    # other embeddings (2026-12-24): bigger general, search-tuned, and an instruction model told to look at depth
    **{f"{n} -> {m}": (lambda n=n, b=b: make_pipeline(emb_as(n), b()), g)
       for n in ("mpnet", "bge", "e5-instruct") for m, b, g in (("logreg", lr, LR_GRID), ("RBF SVM", lambda: SVC(kernel="rbf"), SVM_GRID))},
    "emotions -> logreg": (lambda: make_pipeline(emo(), lr()), LR_GRID),
    "embeddings + emotions -> logreg": (lambda: make_pipeline(emb_emo(), lr()), LR_GRID),
    # mpnet + llm rating: llama rates too deep, mpnet too shallow, so together they might cancel out
    **{f"mpnet + {tag} -> {m}": (lambda llms=llms, b=b: make_pipeline(emb_llm("mpnet", llms), b()), g)
       for tag, llms in (("llama", ["llama"]), ("qwen", ["qwen"]), ("both llms", ["llama", "qwen"]))
       for m, b, g in (("logreg", lr, LR_GRID), ("RBF SVM", lambda: SVC(kernel="rbf"), SVM_GRID))},
}
# SetFit (fine-tuning the embeddings on our labels in every fold) left out for now (2026-12-24). to bring it back:
# uncomment SetFit in features.py, import it here, and add a contender like
#   "SetFit MiniLM": (lambda: make_pipeline(FunctionTransformer(lambda X: list(X["text"])), SetFit("MiniLM")), None),


def load():
    """train questions only (bad ones dropped), with the old score from the pool"""
    pool = {q["id"]: q for q in read_jsonl(POOL_PATH)}
    rows = [r for r in read_jsonl(LABELS_PATH) if r["level"] is not None and pool[r["id"]].get("split", "train") == "train"]
    X = pd.DataFrame({"text": [r["text"] for r in rows], "old_score": [pool[r["id"]]["old_score"] for r in rows]})
    rated = {(g["model"], g["id"]): g["level"] for g in read_jsonl(RATINGS_PATH)}
    for col, model in (("llama", "llama3.1:8b"), ("qwen", "qwen2.5:14b")):
        X[col] = [rated.get((model, r["id"]), -1) for r in rows]  # -1 = not rated (run llm.py)
    return X, np.array([r["level"] for r in rows]), rows


def scores(y, pred):
    far = np.abs(pred - y) == 2
    out = {"accuracy": accuracy_score(y, pred), "macro F1": f1_score(y, pred, average="macro"),
           "far misses": far.mean(), "kappa": cohen_kappa_score(y, pred, weights="linear")}
    p, rc, f, _ = precision_recall_fscore_support(y, pred, labels=[0, 1, 2], zero_division=0)
    for i, short in enumerate(SHORT):
        out[f"{short} precision"], out[f"{short} recall"], out[f"{short} F1"] = p[i], rc[i], f[i]
    return out


def nested_preds(build, grid, X, y, seed):
    """a level for every question, each from a model tuned and fit without it"""
    pred, picks = np.zeros(len(y), dtype=int), []
    for tr, va in StratifiedKFold(5, shuffle=True, random_state=seed).split(X, y):
        if grid is None:
            model = build().fit(X.iloc[tr], y[tr])
        else:
            model = GridSearchCV(build(), grid, cv=StratifiedKFold(3, shuffle=True, random_state=seed), scoring="accuracy")  # one process, so the embedding caches are shared
            model.fit(X.iloc[tr], y[tr])
            picks.append(", ".join(f"{k.split('__')[1]}={v}" for k, v in model.best_params_.items()))
        pred[va] = model.predict(X.iloc[va])
    return pred, picks


def evaluate(build, grid, X, y):
    runs, picks, preds = [], [], []
    for seed in SEEDS:
        pred, p = nested_preds(build, grid, X, y, seed)
        runs.append(scores(y, pred))
        picks += p
        preds.append(pred)
    out = {k: float(np.mean([r[k] for r in runs])) for k in runs[0]}
    out["accuracy spread"] = float(np.std([r["accuracy"] for r in runs]))
    out["tuning picks"] = dict(Counter(picks))
    # confusion from the first shuffle (rows = ur level, columns = the model's)
    out["confusion"] = confusion_matrix(y, preds[0], labels=[0, 1, 2]).tolist()
    out["preds"] = [p.tolist() for p in preds]
    return out


def llm_results(y, rows):
    """cached ratings per model, on every train question and without the ones quoted in the guideline"""
    seen = quoted(GUIDE_PATH.read_text())
    ratings = {}
    for r in read_jsonl(RATINGS_PATH):
        ratings[(r["model"], r["id"])] = r
    out = {}
    for model in MODELS:
        got = [ratings.get((model, r["id"])) for r in rows]
        if None in got:
            print(f"llm {model}: only {sum(g is not None for g in got)}/{len(rows)} rated, run `python3 -m src.ml.depth.llm --model {model}`")
            continue
        pred = np.array([g["level"] for g in got])
        fresh = np.array([norm(r["text"]) not in seen for r in rows])
        s = scores(y, pred)
        s["accuracy spread"] = 0.0
        s["unparsed"] = sum(bool(g.get("unparsed")) for g in got)
        s["accuracy, not quoted in guideline"] = accuracy_score(y[fresh], pred[fresh])
        s["quoted in guideline"] = int((~fresh).sum())
        s["confusion"] = confusion_matrix(y, pred, labels=[0, 1, 2]).tolist()
        s["preds"] = [pred.tolist()]
        out[f"llm {model}"] = s
    return out


def versus(results, y):
    """every pair: % of questions they put in the same level. and each model vs the best on macro F1, with a paired
    bootstrap (resample questions, score both on the same sample): if the gap's 95% range includes 0, it's a tie"""
    names = list(results)
    first = {n: np.array(results[n]["preds"][0]) for n in names}
    agree = {a: {b: float((first[a] == first[b]).mean()) for b in names} for a in names}
    best = max(names, key=lambda n: results[n]["macro F1"])
    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(y), (BOOT, len(y)))
    gaps = {}
    for n in names:
        # every shuffle's predictions paired with the best's same shuffle (llms have one)
        diffs = []
        for b in idx:
            pb = results[best]["preds"][len(diffs) % len(results[best]["preds"])]
            pn = results[n]["preds"][len(diffs) % len(results[n]["preds"])]
            diffs.append(f1_score(y[b], np.array(pb)[b], average="macro") - f1_score(y[b], np.array(pn)[b], average="macro"))
        lo, hi = np.percentile(diffs, [2.5, 97.5])
        gaps[n] = {"gap": float(np.mean(diffs)), "low": float(lo), "high": float(hi), "tie": bool(lo <= 0)}
    return best, agree, gaps


def show(name, s):
    extra = f"  picks {s['tuning picks']}" if s.get("tuning picks") else ""
    if "quoted in guideline" in s:
        extra = f"  (acc {s['accuracy, not quoted in guideline']:.3f} without the {s['quoted in guideline']} quoted in the guideline, {s['unparsed']} unparsed)"
    print(f"{name:34} acc {s['accuracy']:.3f}±{s['accuracy spread']:.3f}  macro F1 {s['macro F1']:.3f}  "
          f"far misses {s['far misses']:.1%}  kappa {s['kappa']:.3f}{extra}")


def main():
    X, y, rows = load()
    print(f"{len(y)} train questions: " + ", ".join(f"{LEVELS[i]} {n}" for i, n in sorted(Counter(y).items())))
    # embed everything once up front
    embed(list(X["text"]))
    for n in ("mpnet", "bge", "e5-instruct"):
        encode(n, X["text"])
    emotions(X["text"])
    results = {}
    for name, (build, grid) in CONTENDERS.items():
        results[name] = evaluate(build, grid, X, y)
        show(name, results[name])
    for name, s in llm_results(y, rows).items():
        results[name] = s
        show(name, s)
    print("\nper level (precision / recall / F1):")
    for name, s in results.items():
        print(f"  {name:34} " + "   ".join(f"{k} {s[f'{k} precision']:.2f}/{s[f'{k} recall']:.2f}/{s[f'{k} F1']:.2f}" for k in SHORT))
    best, agree, gaps = versus(results, y)
    print(f"\nvs the best ({best}), macro F1 gap with 95% range (tie = range includes 0):")
    for name in sorted(gaps, key=lambda n: gaps[n]["gap"]):
        g = gaps[name]
        print(f"  {name:34} {g['gap']:+.3f}  [{g['low']:+.3f}, {g['high']:+.3f}]  {'tie' if g['tie'] else 'worse'}")
    print("\nconfusion (rows = ur level S/DD/A, columns = model's):")
    for name, s in results.items():
        print(f"  {name:34} " + "  ".join(str(r) for r in s["confusion"]))
    RESULTS_PATH.write_text(json.dumps({"n": len(y), "levels": dict(Counter(map(int, y))), "ids": [r["id"] for r in rows],
                                        "best": best, "results": results, "agreement": agree, "vs best": gaps}, indent=2))
    print(f"\nsaved -> {RESULTS_PATH.name}")


if __name__ == "__main__":
    main()
