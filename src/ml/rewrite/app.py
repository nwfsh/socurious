## rewriter step 2: approve or fix the llm's suggestions, one question at a time
## for each question: the model's call (keep / rewrite / drop + why), and u decide: accept it, or pick keep / drop,
## or write the rewrite urself. ur decisions are what goes live later, and they double as the answer key for
## measuring the model (how often it was right)
##
## usage: streamlit run src/ml/rewrite/app.py   (run suggest.py first)

import sys
from pathlib import Path
from collections import Counter
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # streamlit only puts src/ml/rewrite on the path

import streamlit as st

from src.ml.common import read_jsonl, write_jsonl, append_jsonl
from src.ml.rewrite.suggest import SUGGESTIONS_PATH
from src.ml.rewrite.dryrun import DATA_DIR

REVIEWED_PATH = DATA_DIR / "reviewed.jsonl"

st.set_page_config(page_title="socurious rewrites", layout="centered")


def save(s, decision, text):
    append_jsonl(REVIEWED_PATH, {
        "id": s["id"], "text": s["text"],
        "model_decision": s["decision"], "model_rewrite": s["rewrite"],
        "decision": decision, "final_text": text if decision == "rewrite" else "",
        "agrees": decision == s["decision"] and (decision != "rewrite" or text.strip() == s["rewrite"].strip()),
        "reviewed_at": datetime.now().isoformat(),
    })
    st.rerun()


def undo_button(reviewed):
    if st.button("undo last", width="stretch", disabled=not reviewed):
        reviewed.pop()
        write_jsonl(REVIEWED_PATH, reviewed)
        st.rerun()


suggestions = read_jsonl(SUGGESTIONS_PATH)
reviewed = read_jsonl(REVIEWED_PATH)
done = {r["id"] for r in reviewed}
todo = [s for s in suggestions if s["id"] not in done]

# sidebar: how often the model got it right so far (ur calls are the answer key)
if reviewed:
    agree = sum(r["agrees"] for r in reviewed)
    st.sidebar.markdown(f"**model agreed with u** {agree}/{len(reviewed)} ({agree / len(reviewed):.0%})")
    st.sidebar.markdown("**ur calls**  \n" + "  \n".join(f"{k}: {v}" for k, v in Counter(r["decision"] for r in reviewed).items()))
st.sidebar.caption("gender ones: keep = assumes nothing about the reader · rewrite = assumes their gender or who they're into, "
                   "but a neutral version asks the same thing · drop = only makes sense for one gender or body")
st.sidebar.caption("'assumes' ones: keep = almost anyone can answer · rewrite = ask first (\"Have you ever ...? Why?\") · "
                   "drop = only makes sense for very few people")
st.sidebar.caption("'crowd' ones: rewrite = y'all / does anyone -> you · keep = 'anyone' is just someone else · drop = only works asked to a group (a poll)")

if not suggestions:
    st.warning("no suggestions yet, run `python3 -m src.ml.rewrite.suggest` first")
    st.stop()

st.progress(len(done) / len(suggestions), text=f"reviewed {len(done)}/{len(suggestions)}")
if not todo:
    st.success("all reviewed !!")
    undo_button(reviewed)
    st.stop()

s = todo[0]
st.markdown(f"### {s['text']}")
if s.get("kind") == "assumes":
    st.caption("takes the reader's life for granted")
elif s.get("kind") == "crowd":
    st.caption("written to a crowd (y'all, does anyone else...), a card asks one person")
st.markdown(f"model says **{s['decision']}**" + (f": *{s['rewrite']}*" if s["rewrite"] else ""))
st.caption(s["reason"])

if st.button(f"accept: {s['decision']}", type="primary", width="stretch", disabled=s["decision"] == "unsure"):
    save(s, s["decision"], s["rewrite"])

a, b = st.columns(2)
if a.button("keep as is", width="stretch"):
    save(s, "keep", "")
if b.button("drop", width="stretch"):
    save(s, "drop", "")

# key per question, so the box starts from this question's suggestion (or the question itself)
mine = st.text_input("or write the rewrite", value=s["rewrite"] or s["text"], key=f"edit_{s['id']}")
if st.button("save my rewrite", width="stretch", disabled=not mine.strip() or mine.strip() == s["text"].strip()):
    save(s, "rewrite", mine.strip())

st.write("")
undo_button(reviewed)
if reviewed:
    last = reviewed[-1]
    st.caption(f"last: {last['decision']}{': ' + last['final_text'] if last['final_text'] else ''} ← {last['text']}")
