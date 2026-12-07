## step 10: score every model on the locked test set, ONCE (ADR 012)
## models are trained on all of train.jsonl with the settings picked on train cv. nothing here gets tuned on test
## test is read as two sets, never blended (see sample_more.py --test):
##   primary   = pool "random", mirrors real data -> headline: general precision at 0.8 confidence
##   challenge = pool "enriched", the hard group-word questions -> per-label table
## the rules only say directed / general, so they only get the 2-way numbers
## results also saved to data/directed/test_results.json so the notebook doesnt have to retrain
##
## usage: python3 -m src.ml.directed.score_test

import json
import numpy as np
from sklearn.metrics import accuracy_score, average_precision_score, f1_score, precision_recall_fscore_support

from src.ml.directed import boost, logreg
from src.ml.directed.common import DATA_DIR, LABELS, TEST_PATH, read_jsonl
from src.ml.directed.curves import SERVE_THRESHOLD
from src.ml.directed.nb import build as nb_build, load_train
from src.ml.directed.score_rules import rules_predict

RESULTS_PATH = DATA_DIR / "test_results.json"
MODELS = {"L1 logreg": logreg.build, "boosting": boost.build, "naive bayes": nb_build}
SETS = {"primary": "random", "challenge": "enriched"}


def bootstrap_ci(served_general, n=2000, seed=42):
    """95% range for general precision, resampling the served questions. small test = wide range, worth seeing"""
    if len(served_general) == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    means = [rng.choice(served_general, len(served_general)).mean() for _ in range(n)]
    return tuple(np.percentile(means, [2.5, 97.5]))


def score(truth, pred, p_general=None):
    truth, pred = np.array(truth), np.array(pred)
    p, r, f, n = precision_recall_fscore_support(truth, pred, labels=LABELS, zero_division=0)
    out = {"n": len(truth), "accuracy": accuracy_score(truth, pred), "macro f1": f.mean(),
           "directed vs general acc": accuracy_score(truth == "general", pred == "general")}
    for i, l in enumerate(LABELS):
        out[f"{l} P"], out[f"{l} R"], out[f"{l} n"] = p[i], r[i], int(n[i])
    is_general = truth == "general"
    if p_general is not None:
        served = p_general >= SERVE_THRESHOLD
        out["AP general"] = average_precision_score(is_general, p_general)
        out["served"] = int(served.sum())
        out["general P @0.8"] = is_general[served].mean()
        out["general P @0.8 95%"] = bootstrap_ci(is_general[served].astype(float))
        out["weird per 100 served"] = 100 * (~is_general[served]).mean()
        out["good kept @0.8"] = served[is_general].mean()
    return out


def score_two_way(truth, pred):
    """directed vs general only, for the rules + dummy"""
    truth, pred = np.array(truth) == "general", np.array(pred) == "general"
    return {"n": len(truth), "directed vs general acc": accuracy_score(truth, pred),
            "general P (served)": truth[pred].mean(), "good kept": pred[truth].mean(),
            "weird per 100 served": 100 * (~truth[pred]).mean()}


def main():
    texts, labels = load_train()
    test = [r for r in read_jsonl(TEST_PATH) if r["label"] in LABELS]
    print(f"train {len(texts)}, test {len(test)} ({', '.join(f'{k} {sum(r.get('pool') == v for r in test)}' for k, v in SETS.items())})\n")

    fitted = {name: build().fit(texts, labels) for name, build in MODELS.items()}
    results = {}
    for set_name, pool in SETS.items():
        rows = [r for r in test if r.get("pool") == pool]
        x, y = [r["text"] for r in rows], [r["label"] for r in rows]
        res = {}
        for name, model in fitted.items():
            p_general = model.predict_proba(x)[:, list(model.classes_).index("general")]
            res[name] = score(y, model.predict(x), p_general)
        res["always general"] = score(y, ["general"] * len(y))
        res["rules (2-way)"] = score_two_way(y, [rules_predict(t) for t in x])
        results[set_name] = res

        print(f"== {set_name} ({pool}, {len(rows)}) ==")
        for name, s in res.items():
            print(f"  {name}: " + ", ".join(f"{k} {v:.3f}" if isinstance(v, float) else f"{k} {v}" for k, v in s.items()))
        print()

    RESULTS_PATH.write_text(json.dumps(results, indent=2, default=float))
    print(f"saved {RESULTS_PATH}")


if __name__ == "__main__":
    main()
