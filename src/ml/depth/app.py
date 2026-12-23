## labeller for ADR 016: give each question in pool.jsonl its intimacy level (surface / diving deeper / abyss)
## the old pretrained score is never shown, so it can't nudge ur answer
##
## usage: streamlit run src/ml/depth/app.py   (run sample.py first)

import sys
from pathlib import Path
from collections import Counter
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # streamlit only puts src/ml/depth on the path

import streamlit as st

from src.ml.common import read_jsonl, write_jsonl, append_jsonl
from src.ml.depth.common import POOL_PATH, LABELS_PATH, LEVELS, DEFINITIONS

st.set_page_config(page_title="socurious depth labels", layout="centered")


def undo_button(labels):
    if st.button("undo last label", width="stretch", disabled=not labels):
        labels.pop()
        write_jsonl(LABELS_PATH, labels)
        st.rerun()


pool = read_jsonl(POOL_PATH)
labels = read_jsonl(LABELS_PATH)
if not pool:
    st.warning("no pool found, run `python3 -m src.ml.depth.sample` first")
    st.stop()

if labels:
    counts = Counter(r["level"] for r in labels)
    st.sidebar.markdown("**so far**  \n" + "  \n".join(f"{name}: {counts[i]} ({counts[i] / len(labels):.0%})" for i, name in enumerate(LEVELS))
                        + f"  \nbad, left out: {counts[None]}")
st.sidebar.caption("edge cases: docs/guidelines/depth-labelling.md")

done = {r["id"] for r in labels}
skipped = st.session_state.setdefault("skipped", set())
todo = [q for q in pool if q["id"] not in done and q["id"] not in skipped]
st.progress(len(done) / len(pool), text=f"labeled {len(done)}/{len(pool)}")

if not todo:
    if skipped:
        st.info(f"only skipped questions left ({len(skipped)})")
        if st.button("bring skipped back"):
            skipped.clear()
            st.rerun()
    else:
        st.success("all done !!")
    undo_button(labels)
    st.stop()

q = todo[0]
st.markdown(f"### {q['text']}")
for col, (i, name) in zip(st.columns(3), enumerate(LEVELS)):
    if col.button(name, key=f"lvl_{i}", width="stretch", type="primary"):
        append_jsonl(LABELS_PATH, {"id": q["id"], "text": q["text"], "level": i, "labeled_at": datetime.now().isoformat()})
        st.rerun()

## broken or weird questions (like "how many of you..." polls): saved so they're not asked again, but left out of training
if st.button("bad question (leave out of training)", width="stretch"):
    append_jsonl(LABELS_PATH, {"id": q["id"], "text": q["text"], "level": None, "bad": True, "labeled_at": datetime.now().isoformat()})
    st.rerun()

st.write("")
a, b = st.columns(2)
if a.button("skip for now", width="stretch"):
    skipped.add(q["id"])
    st.rerun()
with b:
    undo_button(labels)
if labels:
    last = labels[-1]["level"]
    st.caption(f"last: {'bad, left out' if last is None else LEVELS[last]} ← {labels[-1]['text']}")

with st.expander("definition", expanded=True):
    st.code(DEFINITIONS, language=None, wrap_lines=True)
