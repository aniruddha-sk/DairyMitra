"""
Customer resolution against the logged-in dairy's own customer list.

Customers ("vendors" in the database) are stored with a Marathi name
(`name`, usually Devanagari) and an optional Roman name (`name_en`). Users
type either form, with spelling mistakes, without spaces, with possessive
suffixes ("rameshcha", "पाटलांचे") or only part of the name ("Ramesh").

Rules
* A customer number written as "customer 12", "ग्राहक क्र. 12", "no 12" or
  "#12" is used as is (validated against the dairy's list).
* Names are compared through phonetic keys with an edit-distance tolerance.
* If two or more customers fit almost equally well (two "Ramesh"), the
  result is AMBIGUOUS and the assistant asks which one; it never guesses.
* The directory always comes from the server-side tenant, so another dairy's
  customers can never be matched.
"""
import re
from dataclasses import dataclass, field

from .lexicon import STOPWORDS, strip_suffix
from .normalize import DEVANAGARI, levenshtein, phonetic, transliterate

MIN_TOKEN_SIM = 0.75
ACCEPT = 0.80
AMBIGUITY_MARGIN = 0.06
MAX_OPTIONS = 6

_NUMBER_WORDS = {phonetic(w) for w in (
    "no", "number", "nambar", "num", "kr", "kra", "kramank", "code", "id", "grahak",
    "customer", "vendor", "sabhasad", "member", "khate", "account")} | {
    phonetic(transliterate(w)) for w in ("नंबर", "क्र", "क्रमांक", "ग्राहक", "कोड", "सभासद")}
_HASH_NUMBER = re.compile(r"#\s*(\d{1,6})\b")


@dataclass
class NameResult:
    kind: str = "none"            # none | exact | ambiguous | unknown_number
    vendor_ids: list = field(default_factory=list)
    used: set = field(default_factory=set)
    by_number: bool = False
    number: int = None
    score: float = 0.0
    query: str = ""               # the words that were read as a name


def _name_keys(text):
    if not text:
        return []
    roman = transliterate(text) if DEVANAGARI.search(text) else text.lower()
    parts = re.findall(r"[a-z]+", roman.lower())
    return [phonetic(p) for p in parts if p]


class Directory:
    """Phonetic index of one dairy's customers (built per request)."""

    def __init__(self, vendors):
        self.vendors = {int(v["vendor_id"]): v for v in vendors}
        self.forms = []                     # (vendor_id, [keys])
        self.key_index = {}                 # key -> set(form index)
        for vid, v in self.vendors.items():
            for text in (v.get("name"), v.get("name_en")):
                keys = _name_keys(text)
                if not keys:
                    continue
                if any(f[0] == vid and f[1] == keys for f in self.forms):
                    continue
                fi = len(self.forms)
                self.forms.append((vid, keys))
                for k in keys:
                    self.key_index.setdefault(k, set()).add(fi)
                joined = "".join(keys)
                if len(keys) > 1:
                    self.key_index.setdefault(joined, set()).add(fi)
        self.unique_keys = list(self.key_index)

    def __len__(self):
        return len(self.vendors)

    def get(self, vendor_id):
        return self.vendors.get(int(vendor_id))

    # ------------------------------------------------------------------
    def _token_sims(self, key):
        """{directory key: similarity} for one message token (with stems)."""
        variants = {key, *strip_suffix(key)}
        variants |= {v.rstrip("aeiou") for v in variants}
        variants = {v for v in variants if len(v) >= 3}
        out = {}
        for u in self.unique_keys:
            best = 0.0
            ut = u.rstrip("aeiou")
            for v in variants:
                if len(v) >= 3 and (u.startswith(v) and len(u) - len(v) == 1 or v == ut):
                    best = max(best, 0.8)       # "mor" -> "more", "suntia"/"sunita" tails
                if len(ut) >= 4 and len(v) >= 4 and abs(len(v) - len(ut)) <= 1:
                    d = levenshtein(v, ut, 1)
                    if d <= 1:
                        best = max(best, 1.0 - d / max(len(ut), len(v)))
                if abs(len(v) - len(u)) > max(2, len(u) // 3):
                    continue
                if len(u) <= 3 or len(v) <= 3:
                    sim = 1.0 if u == v else 0.0
                else:
                    limit = max(1, int(len(u) * (1 - MIN_TOKEN_SIM)) + 1)
                    d = levenshtein(v, u, limit)
                    sim = 1.0 - d / max(len(u), len(v))
                if sim > best:
                    best = sim
            if best >= MIN_TOKEN_SIM:
                out[u] = best
        return out

    def resolve(self, raw_text, roman_tokens, keys, candidate_mask):
        """candidate_mask[i] is True for tokens that may belong to a name."""
        result = NameResult()
        n = len(keys)

        # ---------------------------------------------- customer numbers
        number = None
        m = _HASH_NUMBER.search(raw_text or "")
        if m:
            number = int(m.group(1))
        for i in range(1, n):
            if (candidate_mask[i] and re.fullmatch(r"\d{1,6}", roman_tokens[i] or "")
                    and keys[i - 1] in _NUMBER_WORDS):
                number = int(roman_tokens[i])
                result.used.update((i - 1, i))
                break
        if number is not None:
            result.by_number = True
            result.number = number
            if number in self.vendors:
                result.kind = "exact"
                result.vendor_ids = [number]
                result.score = 1.0
            else:
                result.kind = "unknown_number"
            return result

        # ---------------------------------------------- names
        runs, current = [], []
        for i in range(n):
            ok = (candidate_mask[i] and keys[i] and not keys[i][0].isdigit()
                  and len(keys[i]) >= 3 and keys[i] not in STOPWORDS
                  and roman_tokens[i] not in STOPWORDS)
            if ok:
                current.append(i)
            elif current:
                runs.append(current)
                current = []
        if current:
            runs.append(current)
        if not runs or not self.forms:
            return result

        sims = {i: self._token_sims(keys[i]) for run in runs for i in run}
        # A surname can also be a dictionary word (मोरे / "More", "Kale"):
        # a neighbouring non-candidate word counts, but only on an exact match.
        weak = set()
        for run in runs:
            for i in (run[0] - 1, run[-1] + 1):
                if 0 <= i < n and i not in sims and keys[i] and not keys[i][0].isdigit()                         and len(keys[i]) >= 3:
                    exact = {u: 1.0 for u in self.key_index if u == keys[i]}
                    if exact:
                        sims[i] = exact
                        weak.add(i)
                        if i < run[0]:
                            run.insert(0, i)
                        else:
                            run.append(i)
        scored = {}          # vendor_id -> (score, used indexes)
        for run in runs:
            for fi, (vid, vkeys) in enumerate(self.forms):
                joined = "".join(vkeys) if len(vkeys) > 1 else None
                matched_v, used_m, quality = 0, set(), []
                for vk in vkeys:
                    best, best_i = 0.0, None
                    for i in run:
                        s = sims[i].get(vk, 0.0)
                        if s > best and i not in used_m:
                            best, best_i = s, i
                    if best_i is not None:
                        matched_v += 1
                        used_m.add(best_i)
                        quality.append(best)
                if joined:
                    for i in run:
                        s = sims[i].get(joined, 0.0)
                        if s >= ACCEPT and s >= (sum(quality) / len(quality) if quality else 0):
                            matched_v, used_m, quality = len(vkeys), {i}, [s]
                if not matched_v:
                    continue
                q = sum(quality) / len(quality)
                recall = matched_v / len(vkeys)
                # unexplained words right next to the matched ones lower the
                # score ("Ramesh Patil" must beat "Ramesh Pawar")
                if used_m <= weak:
                    continue            # a dictionary word alone is not a name
                span = [i for i in run if min(used_m) - 1 <= i <= max(used_m) + 1
                        and (i not in weak or i in used_m)]
                precision = len(used_m) / max(len(span), 1)
                score = q * (0.55 + 0.25 * recall + 0.20 * precision)
                if score > scored.get(vid, (0, None))[0]:
                    scored[vid] = (score, used_m)

        if not scored:
            return result
        ranked = sorted(scored.items(), key=lambda kv: -kv[1][0])
        best_vid, (best_score, best_used) = ranked[0]
        if best_score < ACCEPT:
            return result
        close = [vid for vid, (s, _) in ranked if s >= ACCEPT and best_score - s < AMBIGUITY_MARGIN]
        result.used = set(best_used)
        result.score = round(best_score, 3)
        result.query = " ".join(roman_tokens[i] for i in sorted(best_used))
        if len(close) > 1:
            result.kind = "ambiguous"
            result.vendor_ids = close[:MAX_OPTIONS]
            for vid in close[:MAX_OPTIONS]:
                result.used |= scored[vid][1]
        else:
            result.kind = "exact"
            result.vendor_ids = [best_vid]
        return result
