## pytorch step 2: fine-tuned. same as torch_frozen.py, but mpnet is unfrozen too, so its weights shift a little
## to fit our labels (hoping it learns to notice WHO a question is aimed at, not just what its about)
## a fresh mpnet is loaded inside each fold, so nothing learnt from one fold's held-out questions leaks into another
## same 5-fold cv on train as nb.py + logreg.py. test.jsonl stays locked
## run: python3 -m src.ml.directed.torch_finetune   (~10 min on the mac gpu)

import numpy as np
import torch
from torch import nn
from sklearn.base import BaseEstimator, ClassifierMixin

from src.ml.depth.features import CACHE, DEVICE, EMBEDDERS
from src.ml.directed.common import LABELS
from src.ml.directed.compare_013 import evaluate, show
from src.ml.directed.logreg import build as build_words_logreg
from src.ml.directed.nb import load_train

EMBEDDER = "mpnet"
CLASSES = sorted(LABELS)  # probability columns in sorted order, same as sklearn models (compare_013.evaluate expects it)


class FineTuned(BaseEstimator, ClassifierMixin):
    """mpnet + a linear head, both trained. takes raw question texts (no Embed step, mpnet is part of the model now).
    fixed epochs, no early stopping (that would need a peek at held-out data)"""

    def __init__(self, epochs=4, lr=2e-5, head_lr=1e-3, batch_size=16, weight_decay=1e-2, seed=42):
        self.epochs = epochs
        self.lr = lr
        self.head_lr = head_lr
        self.batch_size = batch_size
        self.weight_decay = weight_decay
        self.seed = seed

    def _embed(self, texts):
        ## tokenise + run mpnet, gives one 768-number embedding per question (with gradients, unlike .encode())
        feats = self.body_.preprocess(list(texts))
        feats = {k: v.to(DEVICE) if torch.is_tensor(v) else v for k, v in feats.items()}
        return self.body_(feats)["sentence_embedding"]

    def fit(self, texts, y):
        from sentence_transformers import SentenceTransformer
        torch.manual_seed(self.seed)
        self.classes_ = np.unique(y)  # labels, or 0/1/2 when sklearn's cv encodes them first. sorted either way
        texts = np.asarray(texts, dtype=object)
        y = torch.tensor(np.searchsorted(self.classes_, y), device=DEVICE)

        self.body_ = SentenceTransformer(EMBEDDERS[EMBEDDER][0], cache_folder=str(CACHE), device=DEVICE)
        self.head_ = nn.Linear(self.body_.get_embedding_dimension(), len(CLASSES)).to(DEVICE)
        ## mpnet moves slowly (small lr) so it doesnt forget what it already knows, the new head moves faster
        opt = torch.optim.AdamW([
            {"params": self.body_.parameters(), "lr": self.lr},
            {"params": self.head_.parameters(), "lr": self.head_lr},
        ], weight_decay=self.weight_decay)
        loss_fn = nn.CrossEntropyLoss()
        g = torch.Generator().manual_seed(self.seed)

        self.body_.train()
        self.head_.train()
        for _ in range(self.epochs):
            for idx in torch.randperm(len(texts), generator=g).split(self.batch_size):
                opt.zero_grad()
                loss = loss_fn(self.head_(self._embed(texts[idx.numpy()])), y[idx.to(DEVICE)])
                loss.backward()
                opt.step()
        return self

    def predict_proba(self, texts):
        self.body_.eval()
        self.head_.eval()
        texts = list(texts)
        out = []
        with torch.no_grad():
            for i in range(0, len(texts), 32):
                out.append(torch.softmax(self.head_(self._embed(texts[i:i + 32])), dim=1).cpu())
        return torch.cat(out).numpy()

    def predict(self, texts):
        return self.classes_[self.predict_proba(texts).argmax(axis=1)]


if __name__ == "__main__":
    ## same scoring as ADR 013: serve if P(general) >= 0.8, repeated 5-fold cv (3 shuffles), train only
    ## 15 fine-tunes in total, ~10 min
    texts, labels = load_train()
    for name, make in {"words logreg": build_words_logreg, "mpnet fine-tuned": FineTuned}.items():
        show(name, evaluate(make, texts, labels))
