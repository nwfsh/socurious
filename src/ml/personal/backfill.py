## run the shipped personal classifier (ADR 014) over every question already in the questions table
## writes p_personal (migration 009). deletes nothing, the api just stops serving p_personal < 0.7
## dry run by default: prints what WOULD change. pass --write to save
##
## usage: python3 -m src.ml.personal.backfill [--write]

import argparse
import os

import psycopg
from dotenv import load_dotenv

from src.ml.common import ROOT
from src.ml.personal.model import load_or_train
from src.transform.filters import PERSONAL_THRESHOLD, SERVE_THRESHOLD

load_dotenv(ROOT / ".env")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="save to the db (default: dry run)")
    args = parser.parse_args()

    model = load_or_train()
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        rows = conn.execute("SELECT id, text, p_general FROM questions").fetchall()
        probs = model.predict_proba([text for _, text, _ in rows])[:, list(model.classes_).index(True)]
        calls = [(qid, text, p_general, float(p)) for (qid, text, p_general), p in zip(rows, probs)]

        served_now = [c for c in calls if c[2] is not None and c[2] >= SERVE_THRESHOLD]
        print(f"{len(calls)} questions, {len(served_now)} served now (P(general) >= {SERVE_THRESHOLD})")
        for t in (0.6, PERSONAL_THRESHOLD, 0.8, 0.9):
            kept = sum(c[3] >= t for c in served_now)
            print(f"  + P(personal) >= {t}: {kept} served ({kept / len(served_now):.0%})")
        print("examples hidden (served now, lowest P(personal)):")
        for _, text, _, p in sorted(served_now, key=lambda c: c[3])[:6]:
            print(f"  {p:.2f}  {text[:100]}")
        print("examples just under the line:")
        for _, text, _, p in sorted((c for c in served_now if c[3] < PERSONAL_THRESHOLD), key=lambda c: -c[3])[:6]:
            print(f"  {p:.2f}  {text[:100]}")

        if not args.write:
            print("dry run, nothing written. pass --write to save")
            return
        with conn.cursor() as cur:
            cur.executemany("UPDATE questions SET p_personal = %s WHERE id = %s", [(round(p, 3), qid) for qid, _, _, p in calls])
        conn.commit()
        print(f"wrote p_personal for {len(calls)} questions")


if __name__ == "__main__":
    main()
