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
from src.transform.filters import CROWD_PATTERN, PERSONAL_THRESHOLD, SERVE_THRESHOLD, assumes_reader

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
    """served questions with a gender or orientation word, or a body / experience word that implies one (kind "gender"),
    and ones that take something about the reader for granted, like "Why did you cheat?" (kind "assumes", asked with
    ASSUME_PROMPT). a question that's both goes as "assumes", since that's what makes it unanswerable for most people.
    and ones written to a crowd, like "What are y'all having for dinner?" (kind "crowd", CROWD_PROMPT): a card asks one person"""
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        rows = conn.execute("SELECT id, text FROM questions WHERE p_general >= %s AND p_personal >= %s",
                            (SERVE_THRESHOLD, PERSONAL_THRESHOLD)).fetchall()
    out = []
    for qid, text in rows:
        if assumes_reader(text):
            out.append({"id": qid, "text": text, "kind": "assumes"})
        elif CROWD_WORDS.search(text):
            out.append({"id": qid, "text": text, "kind": "crowd"})
        elif GENDER_WORDS.search(text) or BODY_WORDS.search(text):
            out.append({"id": qid, "text": text, "kind": "gender"})
    return out


def pick(cands, n):
    """n random candidates, at least a third of them sexual, so the hard cases show up in a small run"""
    rnd = random.Random(16)
    sexual = [c for c in cands if SEXUAL_WORDS.search(c["text"])]
    other = [c for c in cands if not SEXUAL_WORDS.search(c["text"])]
    k = min(len(sexual), max(n // 3, n - len(other)))
    return rnd.sample(sexual, k) + rnd.sample(other, n - k)


## questions written to a whole forum ("y'all", "you all", "does anyone else...", "who here...") instead of one person
## (2026-12-26, "how many of you..." polls added the same day). "anyone" only counts when it's who's being asked (at the start), not "have you ever told anyone?"
CROWD_WORDS = re.compile(CROWD_PATTERN, re.IGNORECASE)  # from filters.py, so the api hides the same ones
CROWD_PROMPT_VERSION = "crowd-v3"
CROWD_PROMPT = """You edit conversation questions for a card game. Each card is read out to ONE person, who answers it.

This question was written to a whole crowd online ("y'all", "you all", "does anyone else...", "has anybody ever...", "who here..."). Rewrite it so it asks one person, changing as little as possible: "y'all" / "you all" -> "you", "Does anyone else..." -> "Do you...", "Has anyone ever..." -> "Have you ever...". Keep the topic, tone and everything else.

Answer with one of:
- rewrite: the question works for one person once the crowd words are changed.
- keep: it already asks the reader; "anyone" is just someone else in the question ("Has anyone ever lied to you?").
- drop: it only makes sense asked to a crowd (a head count that can't be asked of one person), or it's aimed at one group like "men, ...". "How many of you..." questions usually CAN be asked of one person: rewrite them.
- unsure: you can't tell.

Examples:
"What are y'all listening to lately?" -> rewrite: "What are you listening to lately?"
"How do you all deal with stress at work?" -> rewrite: "How do you deal with stress at work?"
"What do all of you think makes a good friend?" -> rewrite: "What do you think makes a good friend?"
"Does anyone else hate loud chewing?" -> rewrite: "Do you hate loud chewing?"
"Has anybody ever slept through a fire alarm?" -> rewrite: "Have you ever slept through a fire alarm?"
"Who here can whistle with their fingers?" -> rewrite: "Can you whistle with your fingers?"
"Has anyone ever forgotten your birthday?" -> keep ("anyone" is someone else, it already asks the reader)
"How many of y'all have been to Japan?" -> rewrite: "Have you been to Japan?"
"How many of you are happy?" -> rewrite: "Are you happy?"
"How many of you here are left-handed? Let's count" -> drop (only works as a poll of the crowd)

Reply with JSON only: {"decision": "rewrite|keep|drop|unsure", "rewrite": "<the new question, only if rewrite, else empty>", "reason": "<one short sentence>"}

Question: """


## questions that take the reader's life for granted (2026-12-24). examples are written fresh, none from the deck
ASSUME_PROMPT_VERSION = "assumes-v1"
ASSUME_PROMPT = """You edit conversation questions for a card game that friends, family and couples play.

This question takes something about the READER's life for granted: that they did something, something happened to them, or they believe or feel something. That works for whoever it's true for, and is awkward or hurtful for everyone else.

Answer with one of:
- rewrite: ask whether it's true first, then keep the same question, topic and tone. Change as little as possible. Use forms like "Have you ever ...? Why?" or "If you've ever ..., what made you ...?"
- keep: almost everyone can answer it honestly as it is.
- drop: it only makes sense for very few people, or any version that asks first becomes a different or awkward question.
- unsure: you can't tell.

Examples:
"Why did you quit your last job?" -> rewrite: "Have you ever quit a job? Why?"
"What made you move to a new city?" -> rewrite: "If you've ever moved to a new city, what made you do it?"
"Why are you still living with your parents?" -> rewrite: "If you live with your parents, why?"
"Why did you lie to your best friend?" -> rewrite: "Have you ever lied to your best friend? Why?"
"Why do you like the music you like?" -> keep (everyone likes some music)
"What made you smile today?" -> keep (anyone can answer)
"Why did you set your neighbour's car on fire?" -> drop (almost no one can answer)

Reply with JSON only: {"decision": "keep|rewrite|drop|unsure", "rewrite": "<the new question, only if rewrite, else empty>", "reason": "<one short sentence>"}

Question: """


def decide(text, model, prompt=PROMPT):
    res = requests.post(OLLAMA_URL, json={
        "model": model, "stream": False, "format": "json", "options": {"temperature": 0},
        "messages": [{"role": "user", "content": prompt + text}],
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
