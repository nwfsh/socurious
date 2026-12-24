## run the shipped depth model (ADR 016) over every question already in the questions table, writes depth (migration 012)
## dry run by default: prints how the served deck would split, and how it compares to the old score's levels
## pass --write to save
##
## usage: python3 -m src.ml.depth.backfill [--write]

import argparse
import os
from collections import Counter

import numpy as np
import psycopg
from dotenv import load_dotenv

from src.ml.common import ROOT
from src.ml.depth.common import LEVELS
from src.ml.depth.model import levels, load_or_train
from src.transform.filters import PERSONAL_THRESHOLD, SERVE_THRESHOLD

load_dotenv(ROOT / ".env")
OLD_CUTOFFS = (0.10, 0.38)  # the site's levels on the pretrained score until now


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="save to the db (default: dry run)")
    args = parser.parse_args()

    model = load_or_train()
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        rows = conn.execute("SELECT id, text, intimacy_score, p_general, p_personal FROM questions").fetchall()
        depth = levels(model, [r[1] for r in rows])
        served = np.array([r[3] is not None and r[3] >= SERVE_THRESHOLD and r[4] is not None and r[4] >= PERSONAL_THRESHOLD for r in rows])
        old = np.digitize([float(r[2]) for r in rows], OLD_CUTOFFS)
        print(f"{len(rows)} questions, {served.sum()} served")
        for name, lv in (("new depth", depth[served]), ("old score", old[served])):
            c = Counter(lv.tolist())
            print(f"  {name:10} " + "  ".join(f"{LEVELS[i]} {c[i]} ({c[i] / served.sum():.0%})" for i in range(3)))
        moved = Counter(zip(old[served].tolist(), depth[served].tolist()))
        print("  served, old level -> new level: " + ", ".join(f"{LEVELS[a][:7]}->{LEVELS[b][:7]} {n}" for (a, b), n in sorted(moved.items())))

        if not args.write:
            print("dry run, nothing written. pass --write to save")
            return
        with conn.cursor() as cur:
            cur.executemany("UPDATE questions SET depth = %s WHERE id = %s", [(int(d), r[0]) for d, r in zip(depth, rows)])
        conn.commit()
        print(f"wrote depth for {len(rows)} questions")


if __name__ == "__main__":
    main()
