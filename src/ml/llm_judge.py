## can a local llm do the directed and personal jobs straight from the labelling guidelines, as well as the small models?
## same idea as depth's llm.py: nothing trained, the llm reads the guideline and labels each question
##   directed: the 150 random locked test questions (the shipped L1 logreg has a test score on the same ones). edge
##             cases marked (T) are test questions, so they're cut from the prompt (ADR 012: never in an llm prompt)
##   personal: all 500 labels (the shipped model's numbers are nested cv on the same 500). questions quoted in the
##             guideline are flagged and scored separately
## ratings cached in data/<task>/llm_ratings.jsonl, so reruns only ask about new questions
##
## needs ollama running. usage: python3 -m src.ml.llm_judge --task directed|personal [--model llama3.1:8b], then --score

import argparse
import json
import re
import time

import requests

from src.ml.common import ROOT, read_jsonl, append_jsonl

OLLAMA_URL = "http://localhost:11434/api/chat"
MODELS = ("llama3.1:8b", "qwen2.5:14b")
GUIDES = ROOT / "docs" / "guidelines"

TASKS = {
    "directed": {"labels": ROOT / "data" / "directed" / "test.jsonl", "guide": GUIDES / "directed-labelling.md",
                 "options": ["general", "fixable", "unsalvageable"], "out": ROOT / "data" / "directed" / "llm_ratings.jsonl"},
    "personal": {"labels": ROOT / "data" / "personal" / "labels.jsonl", "guide": GUIDES / "personal-labelling.md",
                 "options": ["personal", "not_personal"], "out": ROOT / "data" / "personal" / "llm_ratings.jsonl"},
}


def guide(task):
    text = TASKS[task]["guide"].read_text()
    if task == "directed":
        text = text[:text.index("## Parked")]
        text = "\n".join(l for l in text.split("\n") if "(T)" not in l)  # test-set cases never go in a prompt
    else:
        text = text[:text.index("## Label 2")] + text[text.index("## Edge cases"):]  # niche is parked
    return text.strip()


def norm(q):
    return re.sub(r"[^a-z0-9]+", " ", q.lower().replace("’", "'")).strip()


def quoted(task):
    return {norm(q) for q in re.findall(r'["“](.+?)["”]', guide(task)) if len(q.split()) > 3}


def rows(task):
    """the questions to judge: directed = only the 150 random test ones, personal = all 500"""
    out = [r for r in read_jsonl(TASKS[task]["labels"]) if r["label"] in TASKS[task]["options"]]
    return [r for r in out if r.get("pool") == "random"] if task == "directed" else out


def prompt(task, text):
    opts = "|".join(TASKS[task]["options"])
    return f"""You label conversation questions for a card game, following these guidelines exactly.

{guide(task)}

Reply with JSON only: {{"label": "{opts}", "reason": "<one short sentence>"}}

Question: {text}"""


def rate(task, text, model):
    for attempt in range(3):  # ollama now and then throws a 500 (e.g. swapping models), so try again
        res = requests.post(OLLAMA_URL, json={
            "model": model, "stream": False, "format": "json", "options": {"temperature": 0},
            "messages": [{"role": "user", "content": prompt(task, text)}],
        }, timeout=300)
        if res.ok:
            break
        time.sleep(5 * (attempt + 1))
    else:  # still failing (e.g. "token repeat limit reached", the model got stuck looping): counted like junk
        return {"label": TASKS[task]["options"][-1], "unparsed": True, "error": res.text[:80]}
    content = res.json()["message"]["content"]
    try:
        label = str(json.loads(content).get("label", "")).strip().lower().replace(" ", "_")
        if label not in TASKS[task]["options"]:
            raise ValueError
        return {"label": label}
    except ValueError:  # junk counts as the cautious label (not served), but marked
        return {"label": TASKS[task]["options"][-1], "unparsed": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", choices=TASKS)
    parser.add_argument("--model", default=MODELS[0], choices=MODELS)
    parser.add_argument("--score", action="store_true", help="compare the cached ratings against the shipped small models")
    args = parser.parse_args()
    if args.score:
        return score()
    out = TASKS[args.task]["out"]
    done = {r["id"] for r in read_jsonl(out) if r["model"] == args.model}
    todo = [r for r in rows(args.task) if r["id"] not in done]
    print(f"{args.task}: rating {len(todo)} with {args.model} ({len(done)} cached)")
    for i, r in enumerate(todo, 1):
        append_jsonl(out, {"id": r["id"], "model": args.model, **rate(args.task, r["text"], args.model)})
        if i % 50 == 0:
            print(f"  {i}/{len(todo)}", flush=True)


## ---- scoring: llm vs the shipped small model, on the same questions ----
## usage: python3 -m src.ml.llm_judge --score

def score_llm(task, model):
    from sklearn.metrics import accuracy_score, f1_score
    rs = rows(task)
    got = {r["id"]: r for r in read_jsonl(TASKS[task]["out"]) if r["model"] == model}
    if any(r["id"] not in got for r in rs):
        return None
    y = [r["label"] for r in rs]
    p = [got[r["id"]]["label"] for r in rs]
    keep = "general" if task == "directed" else "personal"
    fresh = [norm(r["text"]) not in quoted(task) for r in rs]
    served = [a for a, b in zip(y, p) if b == keep]
    return {"accuracy": accuracy_score(y, p), "macro F1": f1_score(y, p, average="macro"),
            "served precision": sum(a == keep for a in served) / max(len(served), 1),
            "good kept": sum(a == b == keep for a, b in zip(y, p)) / y.count(keep),
            "accuracy, not quoted": accuracy_score([a for a, f in zip(y, fresh) if f], [b for b, f in zip(p, fresh) if f]),
            "quoted": fresh.count(False), "unparsed": sum(bool(got[r["id"]].get("unparsed")) for r in rs)}


def small_directed():
    """the shipped L1 logreg on the same 150 test questions (scored once in ADR 013, src/ml/directed/score_test.py)"""
    t = json.loads((ROOT / "data" / "directed" / "test_results.json").read_text())["primary"]["L1 logreg"]
    return {"accuracy": t["accuracy"], "macro F1": t["macro f1"], "served precision": t["general P @0.8"],
            "good kept": t["good kept @0.8"], "note": "serving at P(general) >= 0.8, like the site"}


def small_personal():
    """the shipped setup (MiniLM -> logreg, C=10) out of fold on the same 500: labels at 0.5 for accuracy / macro F1,
    and served precision / kept at the site's 0.7 (from the nested cv in compare.py)"""
    import numpy as np
    from sklearn.metrics import accuracy_score, f1_score
    from sklearn.model_selection import StratifiedKFold, cross_val_predict
    from src.ml.personal.model import build, load_labels
    texts, y = load_labels()
    y = np.array(y)
    accs, f1s = [], []
    for seed in (42, 1, 2):
        p = cross_val_predict(build(), texts, y, cv=StratifiedKFold(5, shuffle=True, random_state=seed), method="predict_proba")[:, 1]
        accs.append(accuracy_score(y, p >= 0.5))
        f1s.append(f1_score(y, p >= 0.5, average="macro"))
    c = json.loads((ROOT / "data" / "personal" / "compare.json").read_text())["C meaning"]
    return {"accuracy": float(np.mean(accs)), "macro F1": float(np.mean(f1s)), "served precision": c["P@0.7"],
            "good kept": c["kept@0.7"], "note": "serving at P(personal) >= 0.7, like the site"}


def score():
    out = {}
    for task, small in (("directed", small_directed), ("personal", small_personal)):
        out[task] = {"small model (shipped)": small()}
        for m in MODELS:
            s = score_llm(task, m)
            if s:
                out[task][f"llm {m}"] = s
        print(f"\n{task} ({len(rows(task))} questions)")
        for name, s in out[task].items():
            extra = f"  (acc {s['accuracy, not quoted']:.2f} without the {s['quoted']} quoted in the guideline)" if "quoted" in s else ""
            print(f"  {name:24} acc {s['accuracy']:.2f}  macro F1 {s['macro F1']:.3f}  served precision {s['served precision']:.2f}  "
                  f"good kept {s['good kept']:.2f}{extra}")
    (ROOT / "data" / "llm_vs_small.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
