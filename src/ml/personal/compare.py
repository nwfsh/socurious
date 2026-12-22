## ADR 014 bake-off: which features find personal questions best, on the 500 labelled random served questions
## same fair setup as the ADR 013 rerun: nested cv, every contender gets the same tuning budget
##   inner 3-fold grid picks the settings using only the outer fold's training part (scored on average precision)
##   outer 5-fold (x3 shuffles) scores it on questions the tuning never saw
## everything fit on data (vocabulary, idf, nb counts) is refit inside each fold by the pipeline
## headline: personal precision at P(personal) >= 0.8, plus how many personal questions are kept
## then, for the best contender: the questions it confidently disagrees with u on, and its top words
## results saved to data/personal/compare.json
##
## usage: python3 -m src.ml.personal.compare

import json
import re
from collections import Counter

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, make_pipeline

from src.ml.common import read_jsonl
from src.ml.directed.rarity import Embeddings, embed
from src.ml.personal.common import DATA_DIR, LABELS_PATH

RESULTS_PATH = DATA_DIR / "compare.json"
SEEDS = (42, 1, 2)
THRESHOLDS = (0.7, 0.8, 0.9)
TIE = 0.005  # AP gap smaller than this counts as a tie (about the spread across shuffles)
LR_GRID = {"logisticregression__C": [0.1, 1.0, 10.0], "logisticregression__l1_ratio": [0.0, 1.0]}  # l1_ratio 0 = L2, 1 = L1
NB_GRID = {"multinomialnb__alpha": [0.1, 0.5, 1.0]}

WORD = re.compile(r"[a-z0-9']+")


def analyze(text):
    """1-3 grams + how it opens. the opening carries a lot here: "how to" (advice) vs "how do you", "what's your"
    module level so it pickles"""
    words = WORD.findall(text.lower())
    grams = [" ".join(words[i:i + n]) for n in (1, 2, 3) for i in range(len(words) - n + 1)]
    starts = [f"START_{'_'.join(words[:n])}" for n in (1, 2) if len(words) >= n]
    return grams + starts


def counts():
    return CountVectorizer(analyzer=analyze, min_df=2)  # min_df=2: grams seen once are noise at 500 rows


def tfidf():
    return TfidfVectorizer(analyzer=analyze, min_df=2, sublinear_tf=True)


def lr():
    return LogisticRegression(solver="saga", max_iter=5000, random_state=42)


## (build, grid). D uses tf-idf words, swap to counts() if A beats A' on the run
CONTENDERS = {
    "NB words": (lambda: make_pipeline(counts(), MultinomialNB()), NB_GRID),
    "A words": (lambda: make_pipeline(counts(), lr()), LR_GRID),
    "A' words tf-idf": (lambda: make_pipeline(tfidf(), lr()), LR_GRID),
    "C meaning": (lambda: make_pipeline(Embeddings(), lr()), LR_GRID),
    "D tf-idf + meaning": (lambda: make_pipeline(FeatureUnion([("text", tfidf()), ("emb", Embeddings())]), lr()), LR_GRID),
}


def load():
    rows = read_jsonl(LABELS_PATH)
    return [r["text"] for r in rows], np.array([r["label"] == "personal" for r in rows]), rows


def describe(params):
    if "multinomialnb__alpha" in params:
        return f"alpha={params['multinomialnb__alpha']}"
    return f"C={params['logisticregression__C']} {'L1' if params['logisticregression__l1_ratio'] == 1.0 else 'L2'}"


def nested_probs(build, grid, texts, y, seed):
    """P(personal) for every question, each from a model tuned and fit without it"""
    texts = np.array(texts, dtype=object)
    probs, picks = np.zeros(len(texts)), []
    for tr, va in StratifiedKFold(5, shuffle=True, random_state=seed).split(texts, y):
        search = GridSearchCV(build(), grid, cv=StratifiedKFold(3, shuffle=True, random_state=seed),
                              scoring="average_precision", n_jobs=-1)
        search.fit(list(texts[tr]), y[tr])
        probs[va] = search.predict_proba(list(texts[va]))[:, list(search.best_estimator_.classes_).index(True)]
        picks.append(describe(search.best_params_))
    return probs, picks


def evaluate(build, grid, texts, y):
    runs, picks, all_probs = [], [], []
    for seed in SEEDS:
        probs, p = nested_probs(build, grid, texts, y, seed)
        picks += p
        all_probs.append(probs)
        run = {"AP": average_precision_score(y, probs)}
        for t in THRESHOLDS:
            served = probs >= t
            run[f"P@{t}"] = y[served].mean() if served.any() else float("nan")
            run[f"kept@{t}"] = served[y].mean()
        runs.append(run)
    out = {k: float(np.nanmean([r[k] for r in runs])) for k in runs[0]}
    out["AP spread"] = float(np.std([r["AP"] for r in runs]))
    out["P@0.8 spread"] = float(np.nanstd([r["P@0.8"] for r in runs]))
    out["tuning picks"] = dict(Counter(picks))
    return out, np.mean(all_probs, axis=0)


def disagreements(probs, rows, n=15):
    """where the model is confident and u said the opposite: a slip, or a pattern worth a rule"""
    said_personal = [(p, r) for p, r in zip(probs, rows) if r["label"] == "personal" and p < 0.2]
    said_not = [(p, r) for p, r in zip(probs, rows) if r["label"] != "personal" and p > 0.8]
    print(f"\nu said personal, model says not ({len(said_personal)} under 0.2):")
    for p, r in sorted(said_personal, key=lambda x: x[0])[:n]:
        print(f"  {p:.2f}  {r['text'][:110]}")
    print(f"\nu said not personal, model says personal ({len(said_not)} over 0.8):")
    for p, r in sorted(said_not, key=lambda x: -x[0])[:n]:
        print(f"  {p:.2f}  {r['text'][:110]}")
    return {"said personal, model not": [r["id"] for _, r in said_personal],
            "said not, model personal": [r["id"] for _, r in said_not]}


def top_words(texts, y, picks, n=20):
    """the readable trend: fit the words model on all 500 with its most picked settings, list the heaviest grams"""
    c, penalty = Counter(picks).most_common(1)[0][0].split()
    model = make_pipeline(tfidf(), lr()).set_params(logisticregression__C=float(c[2:]),
                                                    logisticregression__l1_ratio=1.0 if penalty == "L1" else 0.0)
    model.fit(texts, y)
    names = model[0].get_feature_names_out()
    coef = model[-1].coef_[0]
    order = np.argsort(coef)
    print(f"\ntop words (A' fit on all {len(texts)}, {c} {penalty})")
    print("  personal:     " + ", ".join(f"{names[i]} {coef[i]:+.2f}" for i in order[::-1][:n] if coef[i] > 0))
    print("  not personal: " + ", ".join(f"{names[i]} {coef[i]:+.2f}" for i in order[:n] if coef[i] < 0))


def main():
    texts, y, rows = load()
    print(f"{len(texts)} questions, {y.sum()} personal ({y.mean():.0%}). serving everything would be {y.mean():.2f} precision")
    embed(texts)
    results, probs = {}, {}
    for name, (build, grid) in CONTENDERS.items():
        s, probs[name] = evaluate(build, grid, texts, y)
        results[name] = s
        print(f"{name:20} AP {s['AP']:.3f}±{s['AP spread']:.3f}  "
              + "  ".join(f"P@{t} {s[f'P@{t}']:.3f} kept {s[f'kept@{t}']:.2f}" for t in THRESHOLDS)
              + f"  picks {s['tuning picks']}")

    ## ties go to the simpler model: the first contender (in CONTENDERS order) within TIE of the best AP
    top = max(r["AP"] for r in results.values())
    best = next(k for k in CONTENDERS if results[k]["AP"] >= top - TIE)
    print(f"\nbest on AP (simplest within {TIE} of the top): {best}")
    results["disagreements"] = {"model": best, **disagreements(probs[best], rows)}
    top_words(texts, y, list(Counter(results["A' words tf-idf"]["tuning picks"]).elements()))
    RESULTS_PATH.write_text(json.dumps(results, indent=2))
    print(f"\nsaved {RESULTS_PATH.relative_to(DATA_DIR.parents[1])}")


if __name__ == "__main__":
    main()
