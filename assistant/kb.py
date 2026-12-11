"""
DairyPro knowledge base: retrieval-augmented answers to "how do I ..."
questions.

Documents
  assistant/knowledge/*.md — one or more articles per file; each article has
  a front-matter header (id, titles in en/mr/hi, roles, keywords) and a body
  per language (@en / @mr / @hi). Articles are written from the actual
  application code and pages; nothing is described that is not implemented.

Chunks and vectors
  One chunk per article. Its retrieval text is the titles + keywords + all
  three language bodies, transliterated and phonetically folded (see
  normalize.py), so Roman, Devanagari and English questions all reach it.
  Vectors are TF-IDF character n-grams (local, no GPU, no network). When an
  embeddings provider is configured and `python -m assistant.kb build
  --embed` has been run, dense multilingual embeddings are blended in.

Index
  assistant/knowledge/index.json stores the chunks and a hash of the
  sources. At start-up the index is rebuilt in memory if the documents
  changed, so editing a .md file never needs a model retrain.

      python -m assistant.kb build          # write index.json
      python -m assistant.kb check          # exit 1 if index.json is stale
      python -m assistant.kb search "pavti kashi kadhaychi"
"""
import hashlib
import json
import logging
import pathlib
import re
import sys
import threading

from .normalize import phonetic_text

log = logging.getLogger("dairypro.assistant.kb")

KB_DIR = pathlib.Path(__file__).resolve().parent / "knowledge"
INDEX_FILE = KB_DIR / "index.json"
EMBED_FILE = KB_DIR / "embeddings.json"
MIN_SCORE = 0.2
HEAD_WEIGHT = 0.65
_HEADER = re.compile(r"^---\s*$", re.M)


def _sources():
    return sorted(p for p in KB_DIR.glob("*.md"))


def sources_hash():
    h = hashlib.sha256()
    for p in _sources():
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def parse_file(path):
    """[{id, titles, roles, keywords, body: {en, mr, hi}, source}]"""
    text = path.read_text(encoding="utf-8")
    parts = _HEADER.split(text)
    articles = []
    # parts: ['', header1, body1, header2, body2, ...]
    i = 1
    while i + 1 < len(parts):
        header, body = parts[i], parts[i + 1]
        i += 2
        meta = {}
        for line in header.strip().splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
        bodies, current = {}, None
        for line in body.splitlines():
            m = re.match(r"^@(en|mr|hi)\s*$", line.strip())
            if m:
                current = m.group(1)
                bodies[current] = []
            elif current:
                bodies[current].append(line)
        art = {
            "id": meta["id"],
            "titles": {l: meta.get(f"title_{l}", "") for l in ("en", "mr", "hi")},
            "roles": [r.strip() for r in meta.get("roles", "owner,staff").split(",") if r.strip()],
            "keywords": meta.get("keywords", ""),
            "body": {l: "\n".join(v).strip() for l, v in bodies.items()},
            "source": path.name,
        }
        missing = [l for l in ("en", "mr", "hi") if not art["body"].get(l)]
        if missing:
            raise ValueError(f"{path.name}:{art['id']} has no body for {missing}")
        articles.append(art)
    return articles


def load_articles():
    articles = []
    seen = set()
    for p in _sources():
        for a in parse_file(p):
            if a["id"] in seen:
                raise ValueError(f"duplicate knowledge article id {a['id']}")
            seen.add(a["id"])
            articles.append(a)
    return articles


_FUNCTION_CONCEPTS = {"HOW_TO", "CAN", "TELL", "COMMAND", "WHY"}


def focus(text):
    """Phonetic text without question words ("how to", "kasa", "kaise",
    "please"...) that every article title shares, so retrieval compares
    the subject of the question."""
    from .lexicon import keys_for, match, stop_keys
    keys = keys_for(text)
    m = match(text, keys, fuzzy=False)
    stops = stop_keys()
    kept = [k for k, c in zip(keys, m.token_concepts)
            if not (c and c <= _FUNCTION_CONCEPTS) and k not in stops
            and k not in ("i", "a", "an", "to", "do", "the", "can", "my")]
    return " ".join(kept) if kept else phonetic_text(text)


def _head_text(a):
    """Titles + keywords: written the way people ask."""
    return focus(" ".join(list(a["titles"].values()) + [a["keywords"]]))


def _full_text(a):
    return phonetic_text(" ".join([a["body"]["en"], a["body"]["mr"], a["body"]["hi"]]))


def build_index():
    articles = load_articles()
    return {"hash": sources_hash(), "articles": articles,
            "heads": [_head_text(a) for a in articles],
            "texts": [_full_text(a) for a in articles]}


def write_index():
    data = build_index()
    INDEX_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    return data


class KnowledgeBase:
    def __init__(self, data, embeddings=None, embedder=None):
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.articles = data["articles"]
        self.by_id = {a["id"]: a for a in self.articles}
        self.head_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)
        self.heads = self.head_vec.fit_transform(data["heads"])
        self.full_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)
        self.full = self.full_vec.fit_transform(data["texts"])
        self.embeddings = embeddings          # {article_id: [floats]} (optional)
        self.embedder = embedder              # callable(list[str]) -> list[vector]

    def search(self, query, role="owner", k=3):
        """[(score, article)] best first; only articles allowed for the role."""
        q = focus(query)
        head = (self.heads @ self.head_vec.transform([q]).T).toarray().ravel()
        full = (self.full @ self.full_vec.transform([q]).T).toarray().ravel()
        sims = HEAD_WEIGHT * head + (1 - HEAD_WEIGHT) * full
        scores = {a["id"]: float(s) for a, s in zip(self.articles, sims)}
        if self.embeddings and self.embedder:
            try:
                q = self.embedder([query])[0]
                for aid, emb in self.embeddings.items():
                    if aid in scores:
                        scores[aid] = 0.6 * scores[aid] + 0.4 * _cosine(q, emb)
            except Exception:
                log.warning("dense retrieval unavailable; using local vectors only")
        ranked = sorted(((s, self.by_id[aid]) for aid, s in scores.items()),
                        key=lambda x: -x[0])
        allowed = [(s, a) for s, a in ranked if role in a["roles"]]
        return [(round(s, 3), a) for s, a in allowed[:k]]

    def best(self, query, role="owner"):
        hits = self.search(query, role, k=3)
        if not hits or hits[0][0] < MIN_SCORE:
            return None, hits
        return hits[0][1], hits


def _cosine(a, b):
    num = sum(x * y for x, y in zip(a, b))
    da = sum(x * x for x in a) ** 0.5
    db = sum(y * y for y in b) ** 0.5
    return num / (da * db) if da and db else 0.0


_lock = threading.Lock()
_kb = None


def knowledge_base(embedder=None):
    """Load index.json if it matches the documents, otherwise rebuild."""
    global _kb
    if _kb is None:
        with _lock:
            if _kb is None:
                data = None
                if INDEX_FILE.exists():
                    try:
                        data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
                        if data.get("hash") != sources_hash() or "heads" not in data:
                            log.warning("knowledge index is stale; rebuilding in memory "
                                        "(run: python -m assistant.kb build)")
                            data = None
                    except (OSError, ValueError):
                        data = None
                if data is None:
                    data = build_index()
                embeddings = None
                if EMBED_FILE.exists() and embedder is not None:
                    try:
                        stored = json.loads(EMBED_FILE.read_text(encoding="utf-8"))
                        if stored.get("hash") == data["hash"]:
                            embeddings = stored["vectors"]
                    except (OSError, ValueError):
                        embeddings = None
                _kb = KnowledgeBase(data, embeddings, embedder)
    return _kb


def reset():
    global _kb
    _kb = None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "build"
    if cmd == "build":
        data = write_index()
        print(f"knowledge index: {len(data['articles'])} articles -> {INDEX_FILE}")
        if "--embed" in argv:
            from .llm import get_provider
            provider = get_provider()
            if not provider.can_embed():
                print("no embeddings provider configured (set GEMINI_API_KEY or OPENAI_API_KEY)")
                return 1
            texts = [" ".join([" ".join(a["titles"].values()), a["body"]["en"], a["body"]["mr"]])
                     for a in data["articles"]]
            vectors = provider.embed(texts)
            EMBED_FILE.write_text(json.dumps({
                "hash": data["hash"], "model": provider.embed_model,
                "vectors": {a["id"]: v for a, v in zip(data["articles"], vectors)}}),
                encoding="utf-8")
            print(f"embeddings: {len(vectors)} -> {EMBED_FILE}")
        return 0
    if cmd == "check":
        ok = INDEX_FILE.exists() and json.loads(INDEX_FILE.read_text(encoding="utf-8")).get(
            "hash") == sources_hash()
        print("knowledge index up to date" if ok else "knowledge index is STALE: run python -m assistant.kb build")
        return 0 if ok else 1
    if cmd == "search":
        kb = knowledge_base()
        for score, art in kb.search(" ".join(argv[1:]), k=5):
            print(f"{score:.3f}  {art['id']:24} {art['titles']['en']}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
