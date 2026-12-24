## features for the ADR 016 bake-off, beyond the MiniLM embeddings the other models use
##   Embed(name): frozen sentence embeddings from one of EMBEDDERS (pretrained, nothing fit on our labels)
##   Emotions: 28 emotion scores (GoEmotions) per question, e.g. fear, sadness, embarrassment, as extra features
##   SetFit: left out for now (2026-12-24), commented out at the bottom. to bring it back, uncomment it and see the
##           note by CONTENDERS in compare.py. the SetFit idea written out (the setfit package clashes with our
##           transformers version): fine-tune the embedding model so questions with the same level sit closer
##           together (triplet loss), then logreg on top, inside each fold

import numpy as np
import torch
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin
from sklearn.linear_model import LogisticRegression

from src.ml.common import ROOT

CACHE = ROOT / "model_cache"
# name -> (model, prefix put before each question)
EMBEDDERS = {
    "MiniLM": ("sentence-transformers/all-MiniLM-L6-v2", ""),
    "mpnet": ("sentence-transformers/all-mpnet-base-v2", ""),
    "bge": ("BAAI/bge-base-en-v1.5", ""),
    # instruction model: told what to look at, so it leans on how revealing a question is rather than its topic
    "e5-instruct": ("intfloat/multilingual-e5-large-instruct",
                    "Instruct: Classify how personally revealing and vulnerable it is to answer this question honestly\nQuery: "),
}
EMOTIONS_MODEL = "SamLowe/roberta-base-go_emotions"
DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"

_models, _cache = {}, {}


def encoder(name):
    if name not in _models:
        from sentence_transformers import SentenceTransformer
        _models[name] = SentenceTransformer(EMBEDDERS[name][0], cache_folder=str(CACHE), device=DEVICE)
    return _models[name]


def encode(name, texts):
    """embeddings for texts, cached per model so each question is only embedded once a run"""
    texts = list(texts)
    missing = [t for t in dict.fromkeys(texts) if (name, t) not in _cache]
    if missing:
        prefix = EMBEDDERS[name][1]
        for t, v in zip(missing, encoder(name).encode([prefix + m for m in missing], normalize_embeddings=True, batch_size=32)):
            _cache[(name, t)] = v
    return np.vstack([_cache[(name, t)] for t in texts])


class Embed(BaseEstimator, TransformerMixin):
    def __init__(self, name="MiniLM"):
        self.name = name

    def fit(self, texts, y=None):
        return self

    def transform(self, texts):
        return encode(self.name, texts)


_emotions = {}


def emotions(texts):
    texts = list(texts)
    missing = [t for t in dict.fromkeys(texts) if t not in _emotions]
    if missing:
        from transformers import pipeline
        pipe = pipeline("text-classification", model=EMOTIONS_MODEL, top_k=None, device=DEVICE, model_kwargs={"cache_dir": str(CACHE)})
        for t, out in zip(missing, pipe(missing, batch_size=32, truncation=True)):
            _emotions[t] = np.array([s["score"] for s in sorted(out, key=lambda s: s["label"])])
    return np.vstack([_emotions[t] for t in texts])


class Emotions(BaseEstimator, TransformerMixin):
    def fit(self, texts, y=None):
        return self

    def transform(self, texts):
        return emotions(texts)


# class SetFit(BaseEstimator, ClassifierMixin):
#     """fine-tune a copy of the embedding model on this fold's questions, then logreg on its embeddings"""
#
#     def __init__(self, name="MiniLM", epochs=2, C=1.0, seed=42):
#         self.name, self.epochs, self.C, self.seed = name, epochs, C, seed
#
#     def fit(self, texts, y):
#         from sentence_transformers import SentenceTransformer
#         from sentence_transformers.sentence_transformer.losses import BatchAllTripletLoss
#         torch.manual_seed(self.seed)
#         rng = np.random.default_rng(self.seed)
#         texts, y = list(texts), np.asarray(y)
#         prefix = EMBEDDERS[self.name][1]
#         self.model_ = SentenceTransformer(EMBEDDERS[self.name][0], cache_folder=str(CACHE), device=DEVICE)
#         loss = BatchAllTripletLoss(self.model_)
#         opt = torch.optim.AdamW(self.model_.parameters(), lr=2e-5)
#         self.model_.train()
#         for _ in range(self.epochs):
#             order = rng.permutation(len(texts))
#             for i in range(0, len(order), 32):
#                 b = order[i:i + 32]
#                 feats = self.model_.tokenize([prefix + texts[j] for j in b])
#                 feats = {k: v.to(self.model_.device) for k, v in feats.items()}
#                 out = loss([feats], torch.tensor(y[b], device=self.model_.device))
#                 opt.zero_grad()
#                 out.backward()
#                 opt.step()
#         self.model_.eval()
#         self.head_ = LogisticRegression(C=self.C, max_iter=5000, random_state=42).fit(self._embed(texts), y)
#         self.classes_ = self.head_.classes_
#         return self
#
#     def _embed(self, texts):
#         prefix = EMBEDDERS[self.name][1]
#         return self.model_.encode([prefix + t for t in texts], normalize_embeddings=True, batch_size=32)
#
#     def predict(self, texts):
#         return self.head_.predict(self._embed(list(texts)))
