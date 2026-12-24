## the shipped depth model (ADR 016): mpnet embeddings -> RBF SVM (C=10), picked in compare.py, scored once in score_test.py
## Abyss only when it's >= 50% sure, else Diving Deeper: Surface vs deeper has to be clean, DD vs Abyss can blur
## trained on ALL the labels (train + test): the test set already did its job (scored once), so the final model gets
## every label, like ADR 014. the test score stays the honest estimate
##
## usage: python3 -m src.ml.depth.model   (refits and saves, prints a quick sanity check)

import joblib
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.svm import SVC

from src.ml.common import MODELS_DIR, read_jsonl
from src.ml.depth.common import LABELS_PATH, LEVELS
from src.ml.depth.features import Embed

MODEL_PATH = MODELS_DIR / "depth_svm.joblib"
ABYSS_MIN = 0.5


def build():
    return make_pipeline(Embed("mpnet"), SVC(kernel="rbf", C=10, probability=True, random_state=0))


def train():
    rows = [r for r in read_jsonl(LABELS_PATH) if r["level"] is not None]  # bad ones left out
    model = build().fit([r["text"] for r in rows], [r["level"] for r in rows])
    MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    return model


def load_or_train():
    """saved file if there is one, else fit on all the labels and save it.
    models/ is gitignored, so a fresh checkout (like the github action) rebuilds it from the labels. same seed, same model"""
    if MODEL_PATH.exists():
        return joblib.load(MODEL_PATH)
    return train()


def levels(model, texts):
    """0 Surface, 1 Diving Deeper, 2 Abyss for each text (Abyss needs >= 50%, else Diving Deeper)"""
    p = model.predict_proba(list(texts))
    pred = np.array(model.classes_)[p.argmax(1)]
    pred[(pred == 2) & (p[:, list(model.classes_).index(2)] < ABYSS_MIN)] = 1
    return pred.astype(int)


if __name__ == "__main__":
    model = train()
    qs = ["What's your favourite soup?", "What's a childhood memory that stuck with you?", "What's something you've never told anyone?",
          "Can you wiggle your ears?", "What do you wish you could change about yourself?"]
    for q, lvl in zip(qs, levels(model, qs)):
        print(f"  {LEVELS[lvl]:14} {q}")
    print(f"saved {MODEL_PATH}")
