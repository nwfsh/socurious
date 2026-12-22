## labeller for ADR 014: personal / not personal for the random served questions in pool.jsonl (from sample.py)
## (niche is parked until the personal model is built)
##
## usage: streamlit run src/ml/personal/app.py

import sys
from pathlib import Path
from collections import Counter
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # streamlit only puts src/ml/personal on the path

import streamlit as st

from src.ml.common import read_jsonl, write_jsonl, append_jsonl
from src.ml.personal.common import POOL_PATH, LABELS_PATH, KIND_DEFINITION

st.set_page_config(page_title="socurious personal labels", layout="centered")

PASSES = {
    "kind": (LABELS_PATH, ["personal", "not_personal"], KIND_DEFINITION),
}


def undo_button(labels, out_path):
    if st.button("undo last label", width="stretch", disabled=not labels):
        labels.pop()
        write_jsonl(out_path, labels)
        st.rerun()


def label_view(task):
    out_path, options, definition = PASSES[task]
    pool = read_jsonl(POOL_PATH)
    if not pool:
        st.warning("no pool found, run `python3 -m src.ml.personal.sample` first")
        return

    labels = read_jsonl(out_path)
    done = {r["id"] for r in labels}
    skipped = st.session_state.setdefault(f"skipped_{task}", set())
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
        undo_button(labels, out_path)
        return

    q = todo[0]
    st.markdown(f"### {q['text']}")

    cols = st.columns(len(options))
    for col, label in zip(cols, options):
        if col.button(label.replace("_", " "), key=f"{task}_{label}", width="stretch", type="primary"):
            append_jsonl(out_path, {"id": q["id"], "text": q["text"], "label": label, "labeled_at": datetime.now().isoformat()})
            st.rerun()

    st.write("")
    a, b = st.columns(2)
    if a.button("skip for now", width="stretch"):
        skipped.add(q["id"])
        st.rerun()
    with b:
        undo_button(labels, out_path)

    if labels:
        st.caption(f"last: {labels[-1]['label'].replace('_', ' ')} ← {labels[-1]['text']}")

    with st.expander("definition", expanded=True):
        st.code(definition, language=None, wrap_lines=True)


def balance():
    lines = []
    for task, (path, options, _) in PASSES.items():
        labels = read_jsonl(path)
        if labels:
            counts = Counter(r["label"] for r in labels)
            lines.append(" · ".join(f"{o.replace('_', ' ')} {counts[o]} ({counts[o] / len(labels):.0%})" for o in options))
    if lines:
        st.sidebar.markdown("**so far**  \n" + "  \n".join(lines))


balance()
st.sidebar.caption("edge cases: docs/guidelines/personal-labelling.md")
label_view("kind")
