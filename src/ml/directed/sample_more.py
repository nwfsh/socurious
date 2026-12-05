## step 11: add another batch of questions to the TRAIN pool, for more labels (mostly more fixable)
## same two pools as sample.py:
##   enriched = has group words, thats where fixable lives
##   random   = unbiased slice, so the model still sees directed questions WITHOUT group words
##              (keyword-sampled data teaches models the keywords, Wiegand et al. 2019)
## never touches the test pool, and never picks a question already in either pool
## no model is used to pick, so the new labels dont favour logreg over the others
##
## usage: python3 -m src.ml.directed.sample_more [--enriched 35] [--random 15] [--dry-run]
## then label them in the app: streamlit run src/ml/directed/app.py -> train mode

import os
import argparse
import random
import psycopg
from dotenv import load_dotenv
from src.ml.directed.common import (
    ROOT, TEST_POOL_PATH, TRAIN_POOL_PATH,
    passes_format_rules, is_enriched, read_jsonl, append_jsonl,
)

load_dotenv(ROOT / ".env")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--enriched", type=int, default=35)
    parser.add_argument("--random", type=int, default=15)
    parser.add_argument("--dry-run", action="store_true", help="show what would be added, write nothing")
    args = parser.parse_args()

    train_pool = read_jsonl(TRAIN_POOL_PATH)
    taken = {q["id"] for q in read_jsonl(TEST_POOL_PATH)} | {q["id"] for q in train_pool}
    batch = max((q.get("batch", 0) for q in train_pool), default=0) + 1  # the original 300 count as batch 0

    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        rows = conn.execute(
            """SELECT r.id, r.raw_title, s.name
               FROM raw_questions r
               JOIN sources s ON s.id = r.source_id"""
        ).fetchall()

    ## same format rules as sample.py, minus anything already in a pool
    eligible = []
    for raw_id, title, source in rows:
        if raw_id in taken:
            continue
        q = passes_format_rules(title)
        if q is not None:
            eligible.append({"id": raw_id, "text": q, "raw_title": title, "source": source})

    rng = random.Random(1000 + batch)  # different seed per batch, but rerunning the same batch gives the same picks
    rng.shuffle(eligible)

    random_picks = eligible[: args.random]
    picked = {q["id"] for q in random_picks}
    enriched_candidates = [q for q in eligible if q["id"] not in picked and is_enriched(q["text"])]
    enriched_picks = enriched_candidates[: args.enriched]

    for q in random_picks:
        q["pool"] = "random"
    for q in enriched_picks:
        q["pool"] = "enriched"
    new = random_picks + enriched_picks
    for q in new:
        q["batch"] = batch
    rng.shuffle(new)  # mixed, so ur not labelling 35 "men who..." in a row

    print(f"{len(eligible)} unpooled questions pass the format rules, {len(enriched_candidates)} of them enriched")
    print(f"batch {batch}: {len(random_picks)} random + {len(enriched_picks)} enriched = {len(new)}")
    if args.dry_run:
        for q in new[:10]:
            print(f"  [{q['pool']}] {q['text']}")
        print("dry run, nothing written")
        return

    for q in new:
        append_jsonl(TRAIN_POOL_PATH, q)
    print(f"added to {TRAIN_POOL_PATH}, label them in the app's train mode")


if __name__ == "__main__":
    main()
