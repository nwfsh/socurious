## ADR 013 features: word rarity (Zipf, IDF) + sentence embeddings, for the directed classifier
## everything that learns from our questions is fit on the training rows only, and refit per cv fold
## (it lives inside the sklearn pipeline). fixed outside resources (wordfreq, pretrained MiniLM) fit nothing on our data

import numpy as np
from scipy import sparse
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer
from wordfreq import zipf_frequency

from src.ml.directed.common import GROUP_WORDS
from src.ml.directed.features import WORD, analyze

EMBED_MODEL = "all-MiniLM-L6-v2"  # same one dedup uses, ADR 010


def content_words(text):
    """the topic words: no stopwords, no group words (those are the address, not the topic), no tiny words"""
    return [w for w in WORD.findall(text.lower())
            if len(w) > 2 and w not in ENGLISH_STOP_WORDS and not GROUP_WORDS.fullmatch(w)]


## --- Zipf: how rare the rarest topic word is in english overall (0-8 scale, "the" ~7.7, "vasectomy" ~2.5)
## edges from the train distribution, no labels looked at: <2.5 is ~15% of train questions, 2.5-3.5 ~25%
## catch: typos look rare too ("marrital", "unforgiveable")

def zipf_bucket(text):
    z = [zipf_frequency(w, "en") for w in content_words(text)]
    rarest = min(z, default=8.0)
    if rarest < 2.5:
        return "RARE_zipf_very"
    if rarest < 3.5:
        return "RARE_zipf_some"
    return "RARE_zipf_none"


def analyze_zipf(text):
    """the usual features + one zipf bucket token. module level so it pickles"""
    return analyze(text) + [zipf_bucket(text)]


def make_zipf_vectorizer():
    return CountVectorizer(analyzer=analyze_zipf, min_df=2)


## --- IDF: how rare the rarest topic word is in OUR training questions
## fit() only ever sees the training rows. bucketed on the rarest word's document count:
##   0 = never seen in train, 1-2 = seen in 1-2 train questions, 3+ = common here
## leave-one-out on the training rows: a question's own words don't count towards their own document count,
## otherwise every training row has df >= 1 and the model never learns what "never seen" means

class IDFRarity(BaseEstimator, TransformerMixin):
    BUCKETS = ["RARE_idf_unseen", "RARE_idf_1to2", "RARE_idf_common"]

    def fit(self, texts, y=None):
        self.df_ = {}
        for t in texts:
            for w in set(content_words(t)):
                self.df_[w] = self.df_.get(w, 0) + 1
        return self

    def _bucket(self, words, own):
        if not words:
            return 2
        rarest = min(self.df_.get(w, 0) - (1 if own else 0) for w in words)
        return 0 if rarest <= 0 else 1 if rarest <= 2 else 2

    def _onehot(self, texts, own):
        idx = [self._bucket(set(content_words(t)), own) for t in texts]
        return sparse.csr_matrix((np.ones(len(idx)), (np.arange(len(idx)), idx)), shape=(len(idx), 3))

    def fit_transform(self, texts, y=None):
        return self.fit(texts)._onehot(texts, own=True)

    def transform(self, texts):
        return self._onehot(texts, own=False)

    def get_feature_names_out(self, input_features=None):
        return np.array(self.BUCKETS)


## --- sentence embeddings: pretrained, nothing is fit on our data, so caching by text is safe

_ENCODER = None
_CACHE = {}


def embed(texts):
    global _ENCODER
    missing = [t for t in dict.fromkeys(texts) if t not in _CACHE]
    if missing:
        if _ENCODER is None:
            from sentence_transformers import SentenceTransformer
            _ENCODER = SentenceTransformer(EMBED_MODEL)
        for t, v in zip(missing, _ENCODER.encode(missing, normalize_embeddings=True)):
            _CACHE[t] = v
    return np.vstack([_CACHE[t] for t in texts])


class Embeddings(BaseEstimator, TransformerMixin):
    def fit(self, texts, y=None):
        return self

    def transform(self, texts):
        return embed(list(texts))
