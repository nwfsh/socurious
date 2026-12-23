## does an "age" flag help the directed classifier? (idea from 2026-12-23)
## ages like "27M", "men 40+", "in your 30s", "married younger, like 20-22" narrow a question to one group. a plain
## "has a number" flag was checked first and has no signal (38% directed with or without a digit: dates, prices,
## counts), so this only flags ages
## same fair setup as the ADR 013 rerun (compare_013_nested): nested cv, same tuning budget, train only, test not opened
## the live features are untouched; the age flag is added on top here only
## results saved to data/directed/age_compare.json
##
## usage: python3 -m src.ml.directed.compare_age

import json
import re

from sklearn.feature_extraction.text import CountVectorizer
from sklearn.pipeline import make_pipeline

from src.ml.directed.common import DATA_DIR
from src.ml.directed.compare_013_nested import evaluate, lr
from src.ml.directed.features import analyze, make_vectorizer
from src.ml.directed.nb import load_train

RESULTS_PATH = DATA_DIR / "age_compare.json"

AGE = re.compile(
    r"\b\d{1,2}\s?(m|f|yo|y/o|yrs?|years? old)\b"     # 27M, 25 yo, 30 years old
    r"|\b[mf]\s?\d{2}\b"                               # M27
    r"|\b(in (your|their) )?(teens|\d0'?s)\b"          # in your 30s, teens
    r"|\b(under|over|aged?) \d{2}\b(?!\s?\$)"          # over 40 (not "under 50$")
    r"|\b\d{2}\s?(\+|plus)"                            # 40+
    r"|\b\d{2}\s?-\s?\d{2}\b",                         # 20-22
    re.IGNORECASE)


def analyze_age(text):
    """the live features plus one fake word when the question mentions an age. module level so it pickles"""
    return analyze(text) + (["SHAPE_age"] if AGE.search(text) else [])


CONTENDERS = {
    "A words (live)": lambda: make_pipeline(make_vectorizer(), lr()),
    "A words + age": lambda: make_pipeline(CountVectorizer(analyzer=analyze_age, min_df=2), lr()),
}


def main():
    texts, labels = load_train()
    hits = [(t, l) for t, l in zip(texts, labels) if AGE.search(t)]
    print(f"{len(texts)} train questions, {len(hits)} mention an age:")
    for t, l in hits:
        print(f"  [{l}] {t[:90]}")
    results = {"age questions in train": len(hits)}
    for name, build in CONTENDERS.items():
        s = evaluate(build, texts, labels)
        results[name] = s
        print(f"{name:16} genP@.8 {s['general P @0.8']:.3f}  kept {s['good kept @0.8']:.2f}  weird/100 {s['weird per 100 served']:4.1f}  "
              f"AP {s['AP general']:.3f}  fixP {s['fixable P']:.2f} fixR {s['fixable R']:.2f}  mF1 {s['macro f1']:.3f}±{s['macro f1 spread']:.3f}")
    RESULTS_PATH.write_text(json.dumps(results, indent=2))
    print(f"saved {RESULTS_PATH}")


if __name__ == "__main__":
    main()
