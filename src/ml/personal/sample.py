## ADR 014 step 0: pick 100 random SERVED questions (P(general) >= 0.8) to label for both new labels, to see the
## class balance before building a train set. ADR 012 test questions are left out so they stay clean
## run once, then label them in the app
##
## usage: python3 -m src.ml.personal.sample

import os
import random

import psycopg
from dotenv import load_dotenv

from src.ml.common import ROOT, read_jsonl, write_jsonl
from src.ml.personal.common import POOL_PATH, DIRECTED_TEST_PATH
from src.transform.filters import SERVE_THRESHOLD

load_dotenv(ROOT / ".env")
N = 100


def main():
    if read_jsonl(POOL_PATH):
        print(f"{POOL_PATH.relative_to(ROOT)} already exists, delete it first to pick again")
        return
    test_ids = {q["id"] for q in read_jsonl(DIRECTED_TEST_PATH)}
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        rows = conn.execute("SELECT id, text FROM questions WHERE p_general >= %s", (SERVE_THRESHOLD,)).fetchall()
    rows = [r for r in rows if r[0] not in test_ids]
    pool = [{"id": qid, "text": text} for qid, text in random.Random(14).sample(rows, N)]
    write_jsonl(POOL_PATH, pool)
    print(f"picked {N} of {len(rows)} served questions -> {POOL_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
