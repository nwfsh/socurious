## pytorch step 1: frozen. mpnet turns each question into 768 numbers and never changes (frozen),
## only a small head written here in pytorch learns general / fixable / unsalvageable from them
## same 5-fold cv on train as nb.py + logreg.py, so the scores line up. test.jsonl stays locked
## run: python3 -m src.ml.directed.torch_frozen

import numpy as np
import torch
from torch import nn
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from src.ml.depth.features import Embed
from src.ml.directed.common import LABELS
from src.ml.directed.compare_013 import evaluate, show
from src.ml.directed.logreg import build as build_words_logreg
from src.ml.directed.nb import load_train

EMBEDDER = "mpnet"  # same one the depth model uses, already in model_cache
CLASSES = sorted(LABELS)  # probability columns in sorted order, same as sklearn models (compare_013.evaluate expects it)


class Head(nn.Module):
    """the only part that learns: 768 numbers in, a score per label out"""

    def __init__(self, n_in, n_out, hidden=64, dropout=0.3):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_in, hidden),
            nn.ReLU(),
            nn.Dropout(dropout),  # randomly switches off some numbers while training, so it cant just memorise 600 questions
            nn.Linear(hidden, n_out),
        )

    def forward(self, x):
        return self.net(x)


class TorchHead(BaseEstimator, ClassifierMixin):
    """the pytorch head wrapped so sklearn's cv can fit/predict it like any other model.
    trains for a fixed number of epochs (no early stopping, that would need a peek at held-out data)"""

    def __init__(self, hidden=64, dropout=0.3, epochs=60, lr=1e-3, weight_decay=1e-2, seed=42):
        self.hidden = hidden
        self.dropout = dropout
        self.epochs = epochs
        self.lr = lr
        self.weight_decay = weight_decay
        self.seed = seed

    def fit(self, X, y):
        torch.manual_seed(self.seed)
        self.classes_ = np.unique(y)  # labels, or 0/1/2 when sklearn's cv encodes them first. sorted either way
        X = torch.tensor(np.asarray(X), dtype=torch.float32)
        y = torch.tensor(np.searchsorted(self.classes_, y))
        self.model_ = Head(X.shape[1], len(CLASSES), self.hidden, self.dropout)
        opt = torch.optim.AdamW(self.model_.parameters(), lr=self.lr, weight_decay=self.weight_decay)
        loss_fn = nn.CrossEntropyLoss()
        g = torch.Generator().manual_seed(self.seed)
        self.model_.train()
        for _ in range(self.epochs):
            for idx in torch.randperm(len(X), generator=g).split(32):  # batches of 32, shuffled each epoch
                opt.zero_grad()
                loss = loss_fn(self.model_(X[idx]), y[idx])
                loss.backward()  # works out how each weight should move to make the loss smaller
                opt.step()       # moves them a little
        return self

    def predict_proba(self, X):
        self.model_.eval()  # dropout off
        with torch.no_grad():
            logits = self.model_(torch.tensor(np.asarray(X), dtype=torch.float32))
        return torch.softmax(logits, dim=1).numpy()

    def predict(self, X):
        return self.classes_[self.predict_proba(X).argmax(axis=1)]


def build():
    return make_pipeline(Embed(EMBEDDER), TorchHead())


if __name__ == "__main__":
    ## same scoring as ADR 013: serve if P(general) >= 0.8, repeated 5-fold cv (3 shuffles), train only
    texts, labels = load_train()
    contenders = {
        "words logreg": build_words_logreg,
        "mpnet + logreg": lambda: make_pipeline(Embed(EMBEDDER), LogisticRegression(C=10, max_iter=5000)),
        "mpnet frozen": build,
    }
    for name, make in contenders.items():
        show(name, evaluate(make, texts, labels))
