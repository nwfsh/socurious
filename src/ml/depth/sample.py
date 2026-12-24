## ADR 016: pick random SERVED questions (the ones that pass the directed and personal filters) to label for depth.
## random only. split "test" = locked away: never used for training or picking a model, only scored once at the end.
## the first 300 got theirs after labelling (a random 20% of each level, seed 16, bad ones left as train); later
## batches can lock some away with --test, picked at random before anything is labelled
## grows the pool up to --total, keeping what's already there, so labels never go stale
##
## usage: python3 -m src.ml.depth.sample [--total 500 --test 100]

import argparse
import os
import random

import psycopg
from dotenv import load_dotenv

from src.ml.common import ROOT, read_jsonl, write_jsonl
from src.ml.depth.common import POOL_PATH
from src.transform.filters import SERVE_THRESHOLD, PERSONAL_THRESHOLD, mentions_platform

load_dotenv(ROOT / ".env")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--total", type=int, default=300)
    parser.add_argument("--test", type=int, default=0, help="how many of the new questions to lock away as the test set")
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
    # questions that mention reddit / lemmy aren't served anymore, so don't label them either
    rows = [r for r in rows if r[0] not in taken and not mentions_platform(r[1])]
    rng = random.Random(16 + len(pool))
    picked = rng.sample(rows, need)
    test = set(rng.sample(range(need), min(args.test, need)))
    # the old pretrained score is kept alongside, so the bake-off can compare against it. split isn't shown while
    # labelling either (rows without one are train)
    pool += [{"id": qid, "text": text, "old_score": float(score), "split": "test" if i in test else "train"}
             for i, (qid, text, score) in enumerate(picked)]
    write_jsonl(POOL_PATH, pool)
    print(f"added {need} of {len(rows)} unused served questions ({len(test)} locked as test), pool is now {len(pool)} -> {POOL_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
