## ADR 016: score the picked depth model ONCE on the locked test questions (split "test" in pool.jsonl)
## the model: mpnet embeddings -> RBF SVM (C=10, the bake-off's most picked), fit on all train questions.
## Abyss only when the model is >= 50% sure, else Diving Deeper (Surface vs deeper is what has to be clean,
## Diving Deeper vs Abyss can blur). the live old score (cut-offs 0.10 / 0.38) is scored next to it for context,
## it isn't fit on anything
## don't change the model after looking at these, that would make the test set train
## results saved to data/depth/test_results.json
##
## usage: python3 -m src.ml.depth.score_test

import json
from datetime import date

import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.svm import SVC

from src.ml.common import read_jsonl
from src.ml.depth.common import DATA_DIR, POOL_PATH, LABELS_PATH
from src.ml.depth.features import encode

RESULTS_PATH = DATA_DIR / "test_results.json"
ABYSS_MIN = 0.5
LIVE_CUTOFFS = (0.10, 0.38)


def split_rows():
    pool = {q["id"]: q for q in read_jsonl(POOL_PATH)}
    rows = [r | {"old_score": pool[r["id"]]["old_score"], "split": pool[r["id"]].get("split", "train")}
            for r in read_jsonl(LABELS_PATH) if r["level"] is not None]
    return [r for r in rows if r["split"] == "train"], [r for r in rows if r["split"] == "test"]


def predict(model, E):
    p = model.predict_proba(E)
    pred = p.argmax(1)
    pred[(pred == 2) & (p[:, 2] < ABYSS_MIN)] = 1  # unsure Abyss -> Diving Deeper
    return pred


def summary(y, pred):
    c = confusion_matrix(y, pred, labels=[0, 1, 2])
    return {"surface kept": c[0, 0] / c[0].sum(), "deeper kept": c[1:, 1:].sum() / c[1:].sum(),
            "abyss found": int(c[2, 2]), "far misses": int(c[0, 2] + c[2, 0]),
            "accuracy": accuracy_score(y, pred), "macro F1": f1_score(y, pred, average="macro"), "confusion": c.tolist()}


def main():
    train, test = split_rows()
    y_tr, y_te = np.array([r["level"] for r in train]), np.array([r["level"] for r in test])
    model = SVC(kernel="rbf", C=10, probability=True, random_state=0).fit(encode("mpnet", [r["text"] for r in train]), y_tr)
    results = {
        "mpnet -> SVM, Abyss needs 50%": summary(y_te, predict(model, encode("mpnet", [r["text"] for r in test]))),
        "old score, live cut-offs": summary(y_te, np.digitize([r["old_score"] for r in test], LIVE_CUTOFFS)),
    }
    print(f"{len(test)} test questions ({', '.join(f'{n} {k}' for k, n in zip(('Surface', 'DD', 'Abyss'), np.bincount(y_te)))}), "
          f"model fit on {len(train)} train\n")
    for name, s in results.items():
        print(f"{name:32} surface kept {s['surface kept']:.0%}  deeper kept {s['deeper kept']:.0%}  "
              f"abyss found {s['abyss found']}/{(y_te == 2).sum()}  far misses {s['far misses']}  "
              f"acc {s['accuracy']:.2f}  macro F1 {s['macro F1']:.3f}")
        print(f"{'':32} confusion (rows = ur level S/DD/A): {s['confusion']}")
    RESULTS_PATH.write_text(json.dumps({"date": str(date.today()), "n": len(test), "results": results}, indent=2, default=float))
    print(f"\nsaved -> {RESULTS_PATH.name}")


if __name__ == "__main__":
    main()
