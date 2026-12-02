## step 4 model 3: gradient boosting (ADR 012)
## same features + same 5-fold cv as nb.py, train ONLY. test.jsonl stays locked for the final comparison
## the only model that can learn combos, eg START_people + who together

import joblib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import classification_report
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer

from src.ml.directed.common import LABELS, MODELS_DIR
from src.ml.directed.features import make_vectorizer
from src.ml.directed.nb import load_train, cv_predict, to_binary  # reuse so the folds are identical

MODEL_PATH = MODELS_DIR / "directed_boost.joblib"


def to_dense(x):
    """boosting wants a normal array, the vectorizer gives a sparse one. module level so it pickles"""
    return x.toarray()


def build(max_iter=100):
    # kept small on purpose, 300 rows is easy to memorise: shallow trees, 100 rounds, default leaf size 20
    return make_pipeline(
        make_vectorizer(),
        FunctionTransformer(to_dense, accept_sparse=True),
        HistGradientBoostingClassifier(
            max_depth=3, learning_rate=0.1, max_iter=max_iter, early_stopping=False, random_state=42
        ),
    )


if __name__ == "__main__":
    texts, labels = load_train()

    pred = cv_predict(build(), texts, labels)
    print("== boosting, 3 labels (5-fold cv on train) ==")
    print(classification_report(labels, pred, labels=LABELS, zero_division=0))
    print("== boosting, directed vs general ==")
    print(classification_report(to_binary(labels), to_binary(pred), zero_division=0))

    ## refit on all of train and save, test set gets scored once later
    model = build().fit(texts, labels)
    MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    print(f"saved {MODEL_PATH}")
