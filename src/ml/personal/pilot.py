## ADR 014 step 0: label 100 random SERVED questions (P(general) >= 0.8) for both new labels, to see the class balance
## before building a train set. tells us how common personal is, and whether the niche model is worth building
## ADR 012 test questions are left out so they stay clean. these 100 are a pilot: they can join train later, never test
## saves after every answer so u can quit and come back whenever
##
## usage: python3 -m src.ml.personal.pilot

import os
import random
from collections import Counter
from datetime import datetime

import psycopg
from dotenv import load_dotenv

from src.ml.common import ROOT, read_jsonl, write_jsonl, append_jsonl
from src.transform.filters import SERVE_THRESHOLD

load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data" / "personal"
POOL_PATH = DATA_DIR / "pilot_pool.jsonl"
PILOT_PATH = DATA_DIR / "pilot.jsonl"
DIRECTED_TEST_PATH = ROOT / "data" / "directed" / "test_pool.jsonl"
N = 100

HELP = """the test (ADR 014): does the answer tell u something about THEM, or about what they think of something else?
  p  personal     their life, memories, feelings, preferences, hypotheticals about themselves
  d  discussion   a view on a topic outside them: society, the world, other people, facts
then niche: would a typical person need to look it up, or not know what it refers to?
  y  niche        n  not niche

type both in one go, e.g. "pn" or "dy"
  s  skip   u  undo last   ?  help   q  quit"""


def make_pool():
    test_ids = {q["id"] for q in read_jsonl(DIRECTED_TEST_PATH)}
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        rows = conn.execute("SELECT id, text FROM questions WHERE p_general >= %s", (SERVE_THRESHOLD,)).fetchall()
    rows = [r for r in rows if r[0] not in test_ids]
    pool = [{"id": qid, "text": text} for qid, text in random.Random(14).sample(rows, N)]
    write_jsonl(POOL_PATH, pool)
    print(f"picked {N} of {len(rows)} served questions -> {POOL_PATH.relative_to(ROOT)}")
    return pool


def summary(labels):
    n = len(labels)
    if not n:
        return
    kinds = Counter(r["kind"] for r in labels)
    print(f"\n{n} labelled")
    for kind in ("personal", "discussion"):
        rows = [r for r in labels if r["kind"] == kind]
        niche = sum(r["niche"] for r in rows)
        print(f"  {kind:<10} {kinds[kind]:>3} ({kinds[kind] / n:.0%})   niche: {niche} of {len(rows)}")


def main():
    pool = read_jsonl(POOL_PATH) or make_pool()
    labels = read_jsonl(PILOT_PATH)
    done = {r["id"] for r in labels}
    todo = [q for q in pool if q["id"] not in done]

    print(HELP)
    i = 0
    while i < len(todo):
        q = todo[i]
        ans = input(f"\n[{len(labels) + 1}/{len(pool)}] {q['text']}\n> ").strip().lower()
        if ans == "q":
            break
        if ans == "?":
            print(HELP)
            continue
        if ans == "s":
            todo.append(todo.pop(i))
            continue
        if ans == "u":
            if not labels:
                continue
            last = labels.pop()
            write_jsonl(PILOT_PATH, labels)
            todo.insert(i, next(p for p in pool if p["id"] == last["id"]))
            continue
        if len(ans) != 2 or ans[0] not in "pd" or ans[1] not in "yn":
            print('type two letters, e.g. "pn" (personal, not niche)')
            continue
        row = {"id": q["id"], "text": q["text"], "kind": "personal" if ans[0] == "p" else "discussion",
               "niche": ans[1] == "y", "labeled_at": datetime.now().isoformat()}
        append_jsonl(PILOT_PATH, row)
        labels.append(row)
        i += 1

    summary(labels)


if __name__ == "__main__":
    main()
