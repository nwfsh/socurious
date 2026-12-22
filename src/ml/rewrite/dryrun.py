## rewriter dry run: does a local llm (ollama, llama3.1:8b) make the right call on questions that might assume the
## reader's gender or who they're attracted to? decides keep / rewrite / drop / unsure for each, with a reason
## the keyword list only finds candidates (high recall, it decides nothing). the llm decides
## nothing is written to the db: results go to data/rewrite/dryrun_<model>_<prompt>.jsonl for u to review
## the sample is picked once and saved to data/rewrite/sample.jsonl, so every model and prompt is judged on the same questions
##
## needs ollama running: `ollama serve` (and `ollama pull <model>` once)
## usage: python3 -m src.ml.rewrite.dryrun [--model qwen2.5:14b] [--n 30]

import argparse
import json
import os
import random
import re
from collections import Counter

import psycopg
import requests
from dotenv import load_dotenv

from src.ml.common import ROOT, read_jsonl, write_jsonl
from src.transform.filters import PERSONAL_THRESHOLD, SERVE_THRESHOLD

load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data" / "rewrite"
SAMPLE_PATH = DATA_DIR / "sample.jsonl"
OLLAMA_URL = "http://localhost:11434/api/chat"
PROMPT_VERSION = "v2"

GENDER_WORDS = re.compile(
    r"\b(woman|women|man|men|girl|girls|guy|guys|girlfriend|boyfriend|gf|bf|wife|wives|husband|husbands|she|her|herself|"
    r"he|him|his|himself|female|male|ladies|lady|gay|straight|lesbian|bi|feminine|masculine)\b", re.IGNORECASE)
# body / experience words that assume a gender without saying one ("your period cramps", "when you were pregnant")
BODY_WORDS = re.compile(
    r"\b(period|periods|menstrua\w*|pms|pms-ing|pregnan\w*|perimenopaus\w*|menopaus\w*|ovulat\w*|cramps|beard|bra|bras|"
    r"boobs?|breasts?|erections?|penis|dick|vagina|balls|testosterone|trt|bridesmaids?|groomsmen|bachelorette)\b", re.IGNORECASE)
SEXUAL_WORDS = re.compile(r"\b(sex|sexual|bj|blowjob|oral|kink|kinky|hard|erection|dick|penis|vagina|wet|orgasm|horny|hook ?up|nude|naked|fwb)\b",
                          re.IGNORECASE)

## v1 (2026-12-22) kept quiet attraction assumptions ("your girlfriend", "a girl") and rewrote questions only ABOUT a gender
## v2 adds the two tests and examples for both. examples are written fresh, none are from the 30 sample questions
PROMPT = """You edit conversation questions for a card game that friends, family and couples of any gender and sexuality play.

Decide whether the question assumes something about the READER: their gender, or the gender of who they're attracted to, dating or with.

Two tests:
1. Is a gender word about the reader or the reader's (past, current or wanted) partner or crush? Words like "your girlfriend", "your wife", "a girl you like", "asking out a guy", "a woman's place for a hookup", "other women" (implies the reader is a woman) or "other men" (implies the reader is a man) assume the reader's gender or attraction.
2. Or is it just ABOUT a gender, as a topic or third party? "What do men get wrong about...", "the most cowardly thing a man can do", "female athletes", "my brother's wife". These assume nothing about the reader.

Answer with one of:
- keep: it assumes nothing about the reader (test 2, or no gender involved). Do not change questions that are only about a gender.
- rewrite: it assumes the reader's or their partner's gender (test 1), and neutral words (partner, someone, a person, people) give the SAME question. The rewrite must change only the gendered words and keep everything else.
- drop: it assumes the reader's gender (test 1) but only makes sense for one gender or body (anatomy, a specific sex act, an experience only one gender has), so any neutral version would be a different question.
- unsure: you can't tell.

Examples:
"Which actresses do you think are underrated?" -> keep (about women as a topic)
"What do guys usually get wrong about first dates?" -> keep (about men as a topic, not the reader)
"What is the bravest thing a woman has ever done for you?" -> keep (a third party, assumes nothing about the reader)
"What's your favourite memory with your wife?" -> rewrite: "What's your favourite memory with your partner?"
"What made you want to text a girl first?" -> rewrite: "What made you want to text someone first?"
"What is something you do when you visit a guy's place for the first time?" -> rewrite: "What is something you do when you visit a date's place for the first time?"
"How do you handle feeling competitive with other women?" -> rewrite: "How do you handle feeling competitive with other people?"
"What do you love most about your boyfriend's family?" -> rewrite: "What do you love most about your partner's family?"
"What's it like when he goes down on you?" -> drop (a specific sex act with a male partner)
"How do you deal with period cramps at work?" -> drop (only some people can answer)
"What has being a dad taught you about being a man?" -> drop (only men can answer)

Reply with JSON only: {"decision": "keep|rewrite|drop|unsure", "rewrite": "<the new question, only if rewrite, else empty>", "reason": "<one short sentence>"}

Question: """


def candidates():
    """served questions with a gender or orientation word, or a body / experience word that implies one"""
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        rows = conn.execute("SELECT id, text FROM questions WHERE p_general >= %s AND p_personal >= %s",
                            (SERVE_THRESHOLD, PERSONAL_THRESHOLD)).fetchall()
    return [{"id": qid, "text": text} for qid, text in rows if GENDER_WORDS.search(text) or BODY_WORDS.search(text)]


def pick(cands, n):
    """n random candidates, at least a third of them sexual, so the hard cases show up in a small run"""
    rnd = random.Random(16)
    sexual = [c for c in cands if SEXUAL_WORDS.search(c["text"])]
    other = [c for c in cands if not SEXUAL_WORDS.search(c["text"])]
    k = min(len(sexual), max(n // 3, n - len(other)))
    return rnd.sample(sexual, k) + rnd.sample(other, n - k)


def decide(text, model):
    res = requests.post(OLLAMA_URL, json={
        "model": model, "stream": False, "format": "json", "options": {"temperature": 0},
        "messages": [{"role": "user", "content": PROMPT + text}],
    }, timeout=120)
    res.raise_for_status()
    content = res.json()["message"]["content"]
    try:
        out = json.loads(content)
        decision = str(out.get("decision", "")).strip().lower()
        if decision not in {"keep", "rewrite", "drop", "unsure"}:
            raise ValueError
        return {"decision": decision, "rewrite": out.get("rewrite") or "", "reason": out.get("reason", "")}
    except ValueError:  # includes json errors: a refusal or junk counts as unsure, and unsure isn't served
        return {"decision": "unsure", "rewrite": "", "reason": f"unparsed reply: {content[:80]}"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="llama3.1:8b")
    parser.add_argument("--n", type=int, default=30)
    args = parser.parse_args()

    sample = read_jsonl(SAMPLE_PATH)
    if not sample:
        cands = candidates()
        sample = pick(cands, args.n)
        write_jsonl(SAMPLE_PATH, sample)
        print(f"{len(cands)} served questions with a gender word, picked {len(sample)} -> {SAMPLE_PATH.relative_to(ROOT)}")
    print(f"running {len(sample)} questions through {args.model}, prompt {PROMPT_VERSION}\n")
    rows = []
    for q in sample:
        d = decide(q["text"], args.model)
        rows.append({**q, **d, "sexual": bool(SEXUAL_WORDS.search(q["text"])), "prompt": PROMPT_VERSION})
        print(f"[{d['decision']:7}] {q['text'][:95]}")
        if d["rewrite"]:
            print(f"          -> {d['rewrite'][:95]}")
        print(f"          ({d['reason'][:95]})")
    out = DATA_DIR / f"dryrun_{args.model.replace(':', '-')}_{PROMPT_VERSION}.jsonl"
    write_jsonl(out, rows)
    print(f"\n{dict(Counter(r['decision'] for r in rows))}  saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
