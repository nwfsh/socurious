## our own intimacy levels (ADR 016): paths, levels and the definitions shown while labelling
## edge cases and how to decide: docs/guidelines/depth-labelling.md

from src.ml.common import ROOT

DATA_DIR = ROOT / "data" / "depth"
POOL_PATH = DATA_DIR / "pool.jsonl"      # random served questions, picked by sample.py. split "test" = locked away, rest train
LABELS_PATH = DATA_DIR / "labels.jsonl"  # ur labels: 0 surface, 1 diving deeper, 2 abyss
# level None + bad: true = a broken/weird question, never used for training (drop rows where level is None)

LEVELS = ["Surface Level", "Diving Deeper", "Abyss"]

DEFINITIONS = """how much does the honest answer reveal, and how close would u need to be to answer it?
the deep stuff = being open about ur own wants, desires, hopes, feelings. advice is general, so it stays low

Surface Level: very simple everyday things. facts, tastes, habits. ud answer it with anyone
  "favourite soup?"  "can you wiggle your ears?"

Diving Deeper: memories, experiences, feelings, how u see others, opinions on anything debatable or controversial. ud answer it with a friend
  "a childhood memory that stuck?"  "what makes you feel loved?"

Abyss: being open about what u want n desire, how u see urself, fears, regrets, insecurities, pain, secrets. only with someone close
  "your darkest moment?"  "something you notice about yourself that others might not?"

sexual ones go wherever they feel right. unsure between two? pick the lower one"""
