"""
Semantic intent classifier: k-nearest neighbours over character n-gram
TF-IDF vectors of the *phonetic* text of the labelled question dataset
(assistant/data/questions.jsonl, split == "train").

Why character n-grams of phonetic keys: the same question arrives in
Devanagari, Roman script, with spelling mistakes and missing spaces. After
transliteration + phonetic folding these variants share most of their 2-4
character fragments, so similarity survives "dudh/doodh/दूध", "zala/jhala",
"rameshcha/ramesh cha". It needs no GPU, no network and no paid API, and
it is retrained in milliseconds when the dataset changes.

This layer is used when the deterministic rules are not decisive; the
evaluation report (CHATBOT_TESTING.md) measures rules, semantic and the
combination separately.
"""
import json
import pathlib
import threading

from .normalize import phonetic_text

_IGNORED_CONCEPTS = {"TODAY", "YESTERDAY", "DAY_BEFORE", "THIS", "LAST", "TOMORROW"}


def features(text):
    """Phonetic text plus the lexicon concepts as pseudo-words, so typing
    mistakes the lexicon already corrects also help the classifier."""
    from .lexicon import match
    concepts = sorted(c for c in match(text).concepts if c not in _IGNORED_CONCEPTS)
    return phonetic_text(text), " ".join("c_" + c.lower() for c in concepts)

DATASET = pathlib.Path(__file__).resolve().parent / "data" / "questions.jsonl"
MIN_SIMILARITY = 0.42
K = 5

_lock = threading.Lock()
_model = None


def load_examples(path=DATASET, split="train"):
    rows = []
    if not path.exists():
        return rows
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if split is None or row.get("split", "train") == split:
                rows.append(row)
    return rows


class SemanticClassifier:
    def __init__(self, examples):
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.labels = [e["intent"] for e in examples]
        feats = [features(e["text"]) for e in examples]
        self.chars = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)
        self.words = TfidfVectorizer(analyzer="word", token_pattern=r"c_[a-z_]+")
        self.matrix = None
        if feats:
            self.matrix = self._stack(self.chars.fit_transform([f[0] for f in feats]),
                                      self.words.fit_transform([f[1] for f in feats]))

    @staticmethod
    def _stack(a, b):
        from scipy.sparse import hstack
        from sklearn.preprocessing import normalize
        return normalize(hstack([a, b]).tocsr())

    def _vector(self, text):
        f = features(text)
        return self._stack(self.chars.transform([f[0]]), self.words.transform([f[1]]))

    def predict(self, text, k=K):
        """(intent, similarity) of the best weighted vote, or ('unknown', 0)."""
        if self.matrix is None:
            return "unknown", 0.0
        vec = self._vector(text)
        sims = (self.matrix @ vec.T).toarray().ravel()
        if not sims.size:
            return "unknown", 0.0
        top = sims.argsort()[::-1][:k]
        votes = {}
        for i in top:
            if sims[i] <= 0:
                continue
            votes[self.labels[i]] = votes.get(self.labels[i], 0.0) + float(sims[i])
        if not votes:
            return "unknown", 0.0
        intent = max(votes, key=votes.get)
        best = max(float(sims[i]) for i in top if self.labels[i] == intent)
        if best < MIN_SIMILARITY:
            return "unknown", round(best, 3)
        return intent, round(best, 3)


def classifier():
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                _model = SemanticClassifier(load_examples())
    return _model


def reset():
    global _model
    _model = None
