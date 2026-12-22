## labeller for ADR 014 step 0: the 100 pilot questions from sample.py
## each question gets both labels in one click: personal / discussion, and niche or not
##
## usage: streamlit run src/ml/personal/app.py

import sys
from pathlib import Path
from collections import Counter
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # streamlit only puts src/ml/personal on the path

import streamlit as st

from src.ml.common import read_jsonl, write_jsonl, append_jsonl
from src.ml.personal.common import POOL_PATH, PILOT_PATH, DEFINITIONS

st.set_page_config(page_title="socurious personal labels", layout="centered")

BUTTONS = [("personal", False, "personal"), ("personal", True, "personal · niche"),
           ("discussion", False, "discussion"), ("discussion", True, "discussion · niche")]


def undo_button(labels):
    if st.button("undo last label", width="stretch", disabled=not labels):
        labels.pop()
        write_jsonl(PILOT_PATH, labels)
        st.rerun()


def label_view():
    pool = read_jsonl(POOL_PATH)
    if not pool:
        st.warning("no pilot pool found, run `python3 -m src.ml.personal.sample` first")
        return
    labels = read_jsonl(PILOT_PATH)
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
        return

    q = todo[0]
    st.markdown(f"### {q['text']}")

    def save(kind, niche):
        row = {"id": q["id"], "text": q["text"], "kind": kind, "niche": niche, "labeled_at": datetime.now().isoformat()}
        append_jsonl(PILOT_PATH, row)

    cols = st.columns(len(BUTTONS))
    for col, (kind, niche, text) in zip(cols, BUTTONS):
        if col.button(text, key=text, width="stretch", type="primary"):
            save(kind, niche)
            st.rerun()

    st.write("")
    a, b = st.columns(2)
    if a.button("skip for now", width="stretch"):
        skipped.add(q["id"])
        st.rerun()
    with b:
        undo_button(labels)

    if labels:
        last = labels[-1]
        st.caption(f"last: {last['kind']}{' · niche' if last['niche'] else ''} ← {last['text']}")


def balance():
    labels = read_jsonl(PILOT_PATH)
    if not labels:
        return
    kinds = Counter(r["kind"] for r in labels)
    lines = [f"{k}: {kinds[k]} ({kinds[k] / len(labels):.0%}), niche {sum(r['niche'] for r in labels if r['kind'] == k)}"
             for k in ("personal", "discussion")]
    st.sidebar.markdown("**so far**  \n" + "  \n".join(lines))


with st.sidebar.expander("label definitions", expanded=True):
    st.code(DEFINITIONS, language=None, wrap_lines=True)
balance()
label_view()
