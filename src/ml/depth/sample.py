## ADR 016: pick random SERVED questions (the ones that pass the directed and personal filters) to label for depth.
## random only: the model is judged with nested cross-validation on this one pool, like ADR 014
## grows the pool up to --total, keeping what's already there, so labels never go stale
##
## usage: python3 -m src.ml.depth.sample [--total 300]

import argparse
import os
import random

import psycopg
from dotenv import load_dotenv

from src.ml.common import ROOT, read_jsonl, write_jsonl
from src.ml.depth.common import POOL_PATH
from src.transform.filters import SERVE_THRESHOLD, PERSONAL_THRESHOLD

load_dotenv(ROOT / ".env")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--total", type=int, default=300)
    args = parser.parse_args()

    pool = read_jsonl(POOL_PATH)
    need = args.total - len(pool)
    if need <= 0:
        print(f"pool already has {len(pool)}, nothing to add")
        return
    taken = {q["id"] for q in pool}
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        rows = conn.execute("SELECT id, text, intimacy_score FROM questions WHERE p_general >= %s AND p_personal >= %s ORDER BY id",
                            (SERVE_THRESHOLD, PERSONAL_THRESHOLD)).fetchall()
    rows = [r for r in rows if r[0] not in taken]
    # the old pretrained score is kept alongside, so the bake-off can compare against it. not shown while labelling
    pool += [{"id": qid, "text": text, "old_score": float(score)} for qid, text, score in random.Random(16 + len(pool)).sample(rows, need)]
    write_jsonl(POOL_PATH, pool)
    print(f"added {need} of {len(rows)} unused served questions, pool is now {len(pool)} -> {POOL_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
