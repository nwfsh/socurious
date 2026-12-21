## step 4 model 2: L1 logistic regression (ADR 012)
## same features + same 5-fold cv as nb.py, train ONLY. test.jsonl stays locked for the final comparison

import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.pipeline import make_pipeline

from src.ml.directed.common import LABELS, MODELS_DIR
from src.ml.directed.features import make_vectorizer
from src.ml.directed.nb import load_train, cv_predict, to_binary  # reuse so the folds are identical

MODEL_PATH = MODELS_DIR / "directed_logreg.joblib"


def build():
    # l1_ratio=1.0 is pure L1 (penalty="l1" is deprecated in sklearn 1.8+), saga is the solver that does L1 + 3 classes
    return make_pipeline(
        make_vectorizer(),
        LogisticRegression(l1_ratio=1.0, solver="saga", C=1.0, max_iter=5000, random_state=42),
    )


def load_or_train():
    """the shipped model (ADR 013): saved file if there is one, else fit on all of train.jsonl and save it.
    models/ is gitignored, so a fresh checkout rebuilds it from the labels. same seed, same model"""
    if MODEL_PATH.exists():
        return joblib.load(MODEL_PATH)
    texts, labels = load_train()
    model = build().fit(texts, labels)
    MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    return model


def top_weights(model, n=8):
    """L1 zeroes most weights, whats left is the phrases that drive each label"""
    vec, clf = model[0], model[-1]
    names = vec.get_feature_names_out()
    for label, coefs in zip(clf.classes_, clf.coef_):
        kept = (coefs != 0).sum()
        top = sorted(zip(coefs, names), reverse=True)[:n]
        print(f"{label} ({kept} non-zero of {len(names)}): " + ", ".join(f"{w} {c:+.2f}" for c, w in top if c > 0))


if __name__ == "__main__":
    texts, labels = load_train()

    pred = cv_predict(build(), texts, labels)
    print("== L1 logreg, 3 labels (5-fold cv on train) ==")
    print(classification_report(labels, pred, labels=LABELS, zero_division=0))
    print("== L1 logreg, directed vs general ==")
    print(classification_report(to_binary(labels), to_binary(pred), zero_division=0))

    ## refit on all of train and save, test set gets scored once later
    model = build().fit(texts, labels)
    print("== top weights per label (fit on all of train) ==")
    top_weights(model)
    MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    print(f"saved {MODEL_PATH}")
