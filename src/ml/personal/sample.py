## ADR 014: pick random SERVED questions (P(general) >= 0.8) to label personal / not personal. random only, no
## enriched picks: the model is judged with nested cross-validation on this one pool. ADR 012 test questions stay out
## grows the pool up to --total, keeping what's already there (the first 100 were the pilot), so labels never go stale
##
## usage: python3 -m src.ml.personal.sample [--total 500]

import argparse
import os
import random

import psycopg
from dotenv import load_dotenv

from src.ml.common import ROOT, read_jsonl, write_jsonl
from src.ml.personal.common import POOL_PATH, DIRECTED_TEST_PATH
from src.transform.filters import SERVE_THRESHOLD

load_dotenv(ROOT / ".env")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--total", type=int, default=500)
    args = parser.parse_args()

    pool = read_jsonl(POOL_PATH)
    taken = {q["id"] for q in pool} | {q["id"] for q in read_jsonl(DIRECTED_TEST_PATH)}
    need = args.total - len(pool)
    if need <= 0:
        print(f"pool already has {len(pool)}, nothing to add")
        return
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        rows = conn.execute("SELECT id, text FROM questions WHERE p_general >= %s ORDER BY id", (SERVE_THRESHOLD,)).fetchall()
    rows = [r for r in rows if r[0] not in taken]
    pool += [{"id": qid, "text": text} for qid, text in random.Random(len(pool)).sample(rows, need)]
    write_jsonl(POOL_PATH, pool)
    print(f"added {need} of {len(rows)} unused served questions, pool is now {len(pool)} -> {POOL_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
