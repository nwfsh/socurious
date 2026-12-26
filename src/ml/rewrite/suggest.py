## rewriter step 1: the local llm suggests keep / rewrite / drop for every served question with a gender word, every
## one that takes the reader's life for granted ("Why did you cheat?", ASSUME_PROMPT), and every one written to a crowd
## ("What are y'all having for dinner?", CROWD_PROMPT)
## (same candidates and prompts as dryrun.py). nothing goes live: u approve or edit each one in app.py
## saves after every question and skips ones already done, so u can stop and rerun it
##
## needs ollama running (`ollama serve`, `ollama pull llama3.1:8b`)
## usage: python3 -m src.ml.rewrite.suggest [--model llama3.1:8b]

import argparse

from src.ml.common import ROOT, read_jsonl, append_jsonl
from src.ml.rewrite.dryrun import (DATA_DIR, PROMPT, PROMPT_VERSION, ASSUME_PROMPT, ASSUME_PROMPT_VERSION, CROWD_PROMPT,
                                   CROWD_PROMPT_VERSION, candidates, decide)

# which prompt each kind of candidate gets (see candidates() in dryrun.py)
PROMPTS = {"gender": (PROMPT, PROMPT_VERSION), "assumes": (ASSUME_PROMPT, ASSUME_PROMPT_VERSION), "crowd": (CROWD_PROMPT, CROWD_PROMPT_VERSION)}

SUGGESTIONS_PATH = DATA_DIR / "suggestions.jsonl"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="llama3.1:8b")  # as good as qwen2.5:14b on the dry run, and twice as fast
    args = parser.parse_args()

    done = {r["id"] for r in read_jsonl(SUGGESTIONS_PATH)}
    todo = [q for q in candidates() if q["id"] not in done]
    print(f"{len(done)} already suggested, {len(todo)} to go with {args.model}")
    for i, q in enumerate(todo, 1):
        prompt, version = PROMPTS[q["kind"]]
        d = decide(q["text"], args.model, prompt)
        append_jsonl(SUGGESTIONS_PATH, {**q, **d, "model": args.model, "prompt": version})
        print(f"[{i}/{len(todo)}] {q['kind']:7} {d['decision']:7} {q['text'][:80]}")
    print(f"saved to {SUGGESTIONS_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
