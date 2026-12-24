## how much compute each model costs: load time, fit time, and time per question, as multiples of the personal model
## (MiniLM -> logreg, the cheapest live one). covers the live pipeline (topic, old intimacy score, directed, personal),
## the depth contenders, and the local llms, to compare the pipeline against one llm call doing everything
## models run on CPU (like the github action that runs the pipeline); the llms run through ollama on this mac's GPU
## results saved to data/depth/cost.json
##
## usage: python3 -m src.ml.depth.cost   (ollama running for the llm part)

import json
import time

import numpy as np
import requests
import torch

from src.ml.common import ROOT, read_jsonl
from src.ml.depth.common import DATA_DIR, LABELS_PATH
from src.ml.depth.features import EMBEDDERS, CACHE
from src.ml.depth.llm import MODELS, OLLAMA_URL, prompt

RESULTS_PATH = DATA_DIR / "cost.json"
N_SLOW = 15  # questions for the slow ones (zero-shot topic, llms)


def clock(f):
    t = time.perf_counter()
    out = f()
    return out, time.perf_counter() - t


def params(m):
    return sum(p.numel() for p in m.parameters()) / 1e6


def main():
    torch.set_num_threads(max(1, torch.get_num_threads()))
    texts = [r["text"] for r in read_jsonl(LABELS_PATH) if r["level"] is not None]
    out = {}

    def add(name, load=None, fit=None, per_q=None, size=None, note=""):
        out[name] = {"load s": load, "fit s": fit, "per question ms": per_q * 1000 if per_q is not None else None, "params M": size, "note": note}
        sec = lambda v, d: "-" if v is None else f"{v:.{d}f}s"
        print(f"{name:38} load {sec(load, 1):>6}  fit {sec(fit, 2):>7}  per question {per_q * 1000:9.2f} ms  "
              f"{f'{size:.0f}M params' if size else ''}  {note}", flush=True)

    # ---- live pipeline ----
    from src.ml.directed import rarity
    from src.ml.personal.model import build as personal_build, load_labels as personal_labels
    rarity._ENCODER, rarity._CACHE = None, {}
    import src.ml.directed.rarity as r_mod
    from sentence_transformers import SentenceTransformer
    enc, load = clock(lambda: SentenceTransformer(r_mod.EMBED_MODEL, device="cpu"))
    r_mod._ENCODER = enc
    pt, py = personal_labels()
    model, fit = clock(lambda: personal_build().fit(pt, py))
    r_mod._CACHE = {}
    _, t = clock(lambda: model.predict_proba(texts))
    add("live: personal (MiniLM -> logreg)", load, fit, t / len(texts), params(enc), f"fit on {len(pt)} incl. embedding them")

    from src.ml.directed.logreg import build as directed_build
    from src.ml.directed.nb import load_train
    dt, dy = load_train()
    model, fit = clock(lambda: directed_build().fit(dt, dy))
    _, t = clock(lambda: model.predict_proba(texts))
    add("live: directed (words -> L1 logreg)", 0.0, fit, t / len(texts), None, f"fit on {len(dt)}")

    from question_intimacy.predict_intimacy import IntimacyEstimator
    est, load = clock(lambda: IntimacyEstimator(cuda=False))
    _, t = clock(lambda: est.predict(texts, type="list"))
    add("live: old intimacy score (roberta)", load, None, t / len(texts), None, "pretrained, batched like the others")
    _, t = clock(lambda: [est.predict([q], type="list") for q in texts[:60]])
    out["live: old intimacy score (roberta)"]["one at a time ms"] = t / 60 * 1000  # how the pipeline actually calls it
    print(f"{'':38} one at a time (how the pipeline calls it): {t / 60 * 1000:.1f} ms")

    from transformers import pipeline
    from src.transform.classify import categories
    zs, load = clock(lambda: pipeline("zero-shot-classification", model="MoritzLaurer/deberta-v3-large-zeroshot-v2.0", device="cpu"))
    _, t = clock(lambda: [zs(q, categories) for q in texts[:N_SLOW]])
    add("live: topic (zero-shot deberta-large)", load, None, t / N_SLOW, params(zs.model), f"{len(categories)} topics = {len(categories)} passes per question")

    # ---- depth contenders: embed, then fit the head on 234 ----
    from sklearn.linear_model import LogisticRegression
    from sklearn.svm import SVC
    y = np.array([r["level"] for r in read_jsonl(LABELS_PATH) if r["level"] is not None])
    for name, (hf, prefix) in EMBEDDERS.items():
        m, load = clock(lambda: SentenceTransformer(hf, cache_folder=str(CACHE), device="cpu"))
        E, t = clock(lambda: m.encode([prefix + q for q in texts], normalize_embeddings=True, batch_size=32))
        _, fit_lr = clock(lambda: LogisticRegression(max_iter=5000).fit(E, y))
        svm, fit_svm = clock(lambda: SVC(kernel="rbf", C=10).fit(E, y))
        _, t_pred = clock(lambda: svm.predict(E))
        add(f"depth: {name} -> SVM", load, fit_svm, (t + t_pred) / len(texts), params(m), f"logreg fit {fit_lr:.2f}s, {E.shape[1]} dims")
        del m

    # ---- llms through ollama: the depth prompt, warm (model already loaded, prompt prefix cached) ----
    for model in MODELS:
        r0 = requests.post(OLLAMA_URL, json={"model": model, "stream": False, "keep_alive": "5m", "options": {"temperature": 0}, "format": "json",
                                             "messages": [{"role": "user", "content": prompt(texts[0])}]}, timeout=600).json()
        load = r0.get("load_duration", 0) / 1e9
        ds = []
        for q in texts[1:N_SLOW + 1]:
            r = requests.post(OLLAMA_URL, json={"model": model, "stream": False, "keep_alive": "5m", "options": {"temperature": 0}, "format": "json",
                                                "messages": [{"role": "user", "content": prompt(q)}]}, timeout=600).json()
            ds.append(r)
        per_q = np.mean([d["total_duration"] for d in ds]) / 1e9
        prompt_toks = int(np.mean([d.get("prompt_eval_count", 0) for d in ds]))
        out_toks = int(np.mean([d.get("eval_count", 0) for d in ds]))
        prefill = np.mean([d.get("prompt_eval_duration", 0) for d in ds]) / 1e9
        add(f"llm: {model} (depth prompt)", load, None, per_q, None,
            f"GPU. ~{prompt_toks} prompt tokens read ({prefill:.1f}s), {out_toks} written")

    base = out["live: personal (MiniLM -> logreg)"]["per question ms"]
    for v in out.values():
        v["x personal"] = v["per question ms"] / base if v["per question ms"] else None
    live = sum(out[k]["per question ms"] for k in out if k.startswith("live:"))
    print(f"\nper question, as multiples of the personal model ({base:.1f} ms):")
    for k, v in out.items():
        print(f"  {k:38} {v['x personal']:10.1f}x")
    print(f"  {'whole live pipeline (all 4 together)':38} {live / base:10.1f}x  ({live:.0f} ms)")
    RESULTS_PATH.write_text(json.dumps({"n": len(texts), "results": out, "live pipeline ms": live}, indent=2))
    print(f"saved -> {RESULTS_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
