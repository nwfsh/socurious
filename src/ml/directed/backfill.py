## run the shipped directed classifier (ADR 013) over every question already in the questions table
## writes directed_label + p_general (migration 008). deletes nothing, the api just stops serving p_general < 0.8
## dry run by default: prints what WOULD change. pass --write to save
##
## usage: python3 -m src.ml.directed.backfill [--write]

import argparse
import os
from collections import Counter

import psycopg
from dotenv import load_dotenv

from src.ml.directed.common import ROOT
from src.transform.filters import SERVE_THRESHOLD, directed_classify

load_dotenv(ROOT / ".env")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="save to the db (default: dry run)")
    args = parser.parse_args()

    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        rows = conn.execute("SELECT id, text FROM questions").fetchall()
        calls = [(qid, text, *directed_classify(text)) for qid, text in rows]

        served = [c for c in calls if c[3] >= SERVE_THRESHOLD]
        print(f"{len(calls)} questions. served at P(general) >= {SERVE_THRESHOLD}: {len(served)} ({len(served) / len(calls):.0%})")
        print("hidden by label:", dict(Counter(c[2] for c in calls if c[3] < SERVE_THRESHOLD)))
        print("examples hidden:")
        for _, text, label, p in sorted((c for c in calls if c[3] < SERVE_THRESHOLD), key=lambda c: c[3])[:8]:
            print(f"  {p:.2f} [{label}] {text}")

        if not args.write:
            print("dry run, nothing written. pass --write to save")
            return
        with conn.cursor() as cur:
            cur.executemany("UPDATE questions SET directed_label = %s, p_general = %s WHERE id = %s",
                            [(label, round(p, 3), qid) for qid, _, label, p in calls])
        conn.commit()
        print(f"wrote directed_label + p_general for {len(calls)} questions")


if __name__ == "__main__":
    main()
