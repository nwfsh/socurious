## ADR 016 bake-off contender: a local llm rates each question's depth straight from the labelling guideline
## nothing is trained, so it's scored on the same train questions as the others (no folds needed). the guideline's
## examples and edge cases are questions from the labels though, so those few are flagged and scored separately
## ratings are cached in data/depth/llm_ratings.jsonl, so reruns only ask about new questions
## test questions are only rated with --test, once the bake-off has picked a winner
##
## two models: qwen2.5:14b (bigger, slower) and llama3.1:8b (smaller, the one the rewriter uses), to see if size matters
## needs ollama running: `ollama serve` (and `ollama pull <model>` once)
## usage: python3 -m src.ml.depth.llm [--model llama3.1:8b] [--test]

import argparse
import json
import re

import requests

from src.ml.common import ROOT, read_jsonl, append_jsonl
from src.ml.depth.common import DATA_DIR, POOL_PATH, LABELS_PATH

RATINGS_PATH = DATA_DIR / "llm_ratings.jsonl"
GUIDE_PATH = ROOT / "docs" / "guidelines" / "depth-labelling.md"
OLLAMA_URL = "http://localhost:11434/api/chat"
MODELS = ("qwen2.5:14b", "llama3.1:8b")
NAMES = {"surface": 0, "diving deeper": 1, "abyss": 2}


def guide():
    """the guideline from "The test" up to the change log: the definitions, rules and edge cases"""
    text = GUIDE_PATH.read_text()
    return text[text.index("## The test"):text.index("## Change log")].strip()


def quoted(text):
    """questions quoted in the guideline (in *"..."*), to flag the ones the llm has already seen an answer for"""
    return {norm(q) for q in re.findall(r'\*"(.+?)"\*', text)}


def norm(q):
    return re.sub(r"[^a-z0-9]+", " ", q.lower().replace("’", "'")).strip()


def prompt(text):
    return f"""You sort conversation questions for a card game into three intimacy levels, following these guidelines exactly.

{guide()}

Reply with JSON only: {{"level": "Surface|Diving Deeper|Abyss", "reason": "<one short sentence>"}}

Question: {text}"""


def rate(text, model):
    res = requests.post(OLLAMA_URL, json={
        "model": model, "stream": False, "format": "json", "options": {"temperature": 0},
        "messages": [{"role": "user", "content": prompt(text)}],
    }, timeout=300)
    res.raise_for_status()
    content = res.json()["message"]["content"]
    try:
        out = json.loads(content)
        level = NAMES[str(out.get("level", "")).strip().lower().replace(" level", "")]
        return {"level": level, "reason": out.get("reason", "")}
    except (ValueError, KeyError):  # junk or a refusal: counted as Surface (the "unsure -> lower" rule), but marked
        return {"level": 0, "reason": f"unparsed reply: {content[:80]}", "unparsed": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=MODELS[0], choices=MODELS)
    parser.add_argument("--test", action="store_true", help="also rate the locked test questions (only once a winner is picked)")
    args = parser.parse_args()

    split = {q["id"]: q.get("split", "train") for q in read_jsonl(POOL_PATH)}
    labelled = [r for r in read_jsonl(LABELS_PATH) if r["level"] is not None and (args.test or split[r["id"]] == "train")]
    done = {r["id"] for r in read_jsonl(RATINGS_PATH) if r["model"] == args.model}
    todo = [r for r in labelled if r["id"] not in done]
    print(f"rating {len(todo)} questions with {args.model} ({len(labelled) - len(todo)} cached)")
    for i, r in enumerate(todo, 1):
        out = rate(r["text"], args.model)
        append_jsonl(RATINGS_PATH, {"id": r["id"], "model": args.model, **out})
        if i % 20 == 0:
            print(f"  {i}/{len(todo)}", flush=True)
    print(f"done -> {RATINGS_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
