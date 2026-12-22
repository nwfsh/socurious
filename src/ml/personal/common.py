## personal vs not personal bits (ADR 014): paths and label definitions
## shared helpers (jsonl, ROOT) live in src/ml/common.py

from src.ml.common import ROOT

DATA_DIR = ROOT / "data" / "personal"
## one pool of random served questions, no separate test set: the model is judged with nested cross-validation
POOL_PATH = DATA_DIR / "pool.jsonl"      # random served questions, grown by sample.py (the first 100 were the pilot)
LABELS_PATH = DATA_DIR / "labels.jsonl"  # ur labels: personal / not_personal
DIRECTED_TEST_PATH = ROOT / "data" / "directed" / "test_pool.jsonl"

## shown under each step in the app. edge cases and how to decide: docs/guidelines/personal-labelling.md
KIND_DEFINITION = """does the answer tell u something about THEM, or about what they think of something ELSE?

personal: from their own life. memories, feelings, habits, preferences, values, relationships, what they'd do in a hypothetical
  "what celebrity's death really affected you?"  "would you rather ..."  "what made you believe ghosts are real?"

not personal: everything else. opinions on the world, debates, facts, trivia, advice, recommendations
  "is reincarnation real?"  "what do you think is the right age to marry?"  "how does europe make money?"

"you" doesn't make it personal: ask what the answer is ABOUT"""

NICHE_DEFINITION = """could a typical person answer it without looking anything up, and know what it refers to?

not niche: anyone can answer from what they know or have lived. famous things are fine (GTA, Spider-Man, Scrubs). opinions on big topics are fine
  "was the universe always there?"  "what's the first comic book you read?"

niche: they'd need to look it up, or wouldn't know the reference. a specific game, subreddit, subculture, specialist fact
  "favourite flash games on sites like Y8?"  "how does europe make money?"

unsure if it's famous? would most of ur friends and family know it?"""

