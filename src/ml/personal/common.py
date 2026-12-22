## personal vs discussion bits (ADR 014): paths and label definitions
## shared helpers (jsonl, ROOT) live in src/ml/common.py

from src.ml.common import ROOT

DATA_DIR = ROOT / "data" / "personal"
POOL_PATH = DATA_DIR / "pilot_pool.jsonl"   # 100 random served questions, picked once by sample.py
PILOT_PATH = DATA_DIR / "pilot.jsonl"       # ur labels for them. a pilot: can join train later, never test
DIRECTED_TEST_PATH = ROOT / "data" / "directed" / "test_pool.jsonl"

DEFINITIONS = """the test (ADR 014): does the answer tell u something about THEM, or about what they think of something else?
  personal     their life, memories, feelings, preferences, hypotheticals about themselves
  discussion   a view on a topic outside them: society, the world, other people, facts

niche: would a typical person need to look it up, or not know what it refers to?"""
