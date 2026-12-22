## the shipped personal classifier (ADR 014): sentence embeddings -> logreg, won the bake-off in compare.py
## settings are the bake-off's most picked: C=10, L2 (10 of 15 outer folds)
## trained on all 500 labels in labels.jsonl
##
## usage: python3 -m src.ml.personal.model   (refits and saves, prints a quick sanity check)

import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from src.ml.common import MODELS_DIR, read_jsonl
from src.ml.directed.rarity import Embeddings
from src.ml.personal.common import LABELS_PATH

MODEL_PATH = MODELS_DIR / "personal_logreg.joblib"


def build():
    return make_pipeline(Embeddings(), LogisticRegression(C=10.0, l1_ratio=0.0, solver="saga", max_iter=5000, random_state=42))


def load_labels():
    rows = read_jsonl(LABELS_PATH)
    return [r["text"] for r in rows], [r["label"] == "personal" for r in rows]


def train():
    texts, y = load_labels()
    model = build().fit(texts, y)
    MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    return model


def load_or_train():
    """saved file if there is one, else fit on all the labels and save it.
    models/ is gitignored, so a fresh checkout (like the github action) rebuilds it from the labels. same seed, same model"""
    if MODEL_PATH.exists():
        return joblib.load(MODEL_PATH)
    return train()


if __name__ == "__main__":
    model = train()
    for q in ["What's a fear you've never told anyone?", "Is AI art real art?", "How does Europe make money?",
              "What do you do when you're anxious?", "How to get a job?"]:
        p = model.predict_proba([q])[0][list(model.classes_).index(True)]
        print(f"  {p:.2f}  {q}")
    print(f"saved {MODEL_PATH}")
