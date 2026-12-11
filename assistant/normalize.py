"""
Text normalisation shared by intent detection, entity extraction, customer
name matching and knowledge-base retrieval.

DairyPro users write the same question in Devanagari Marathi/Hindi, in Roman
script ("aaj kiti dudh zala"), in English, or in a mix. Everything is mapped
to one comparable form:

1. Unicode NFC, lower case, Devanagari digits -> ASCII digits.
2. Devanagari is transliterated to a simple Roman form (रमेश पाटील ->
   "ramesh paatiil").
3. A phonetic key folds the spelling variants people actually type
   (aa/a, ee/ii/i, oo/uu/u, w/v, z/j, sh/s, doubled letters, aspirates), so
   "dudh", "doodh", "दूध" and "dudhh" share one key.

Nothing here translates meaning: names, numbers and dates are preserved.
"""
import re
import unicodedata

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# --------------------------------------------------------------------------
# Devanagari -> Roman (simplified, schwa dropped at word end)
# --------------------------------------------------------------------------
_CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "क़": "k", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "d", "ढ़": "dh", "फ़": "f", "य़": "y",
}
_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ii", "उ": "u", "ऊ": "uu", "ऋ": "ru",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ॲ": "a", "ऑ": "o", "ऍ": "e",
}
_MATRAS = {
    "ा": "aa", "ि": "i", "ी": "ii", "ु": "u", "ू": "uu", "ृ": "ru",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॅ": "e", "ॉ": "o",
}
_VIRAMA = "्"
_NUKTA = "़"
_SIGNS = {"ं": "n", "ँ": "n", "ः": "h"}


def _units(word):
    """Split one Devanagari word into syllable units:
    [consonants, vowel, inherent?, sign] (vowel '' after a virama)."""
    units = []
    for ch in word:
        if ch == _NUKTA:
            continue
        if ch in _CONS:
            if units and units[-1][1] == "" and units[-1][2] == "virama":
                units[-1][0] += _CONS[ch]          # conjunct: क्ष, न्स ...
                units[-1][2] = True
                units[-1][1] = "a"
            else:
                units.append([_CONS[ch], "a", True, ""])
        elif ch in _MATRAS and units:
            units[-1][1] = _MATRAS[ch]
            units[-1][2] = False
        elif ch == _VIRAMA and units:
            units[-1][1] = ""
            units[-1][2] = "virama"
        elif ch in _SIGNS and units:
            units[-1][3] += _SIGNS[ch]
        elif ch in _VOWELS:
            units.append(["", _VOWELS[ch], False, ""])
        else:
            units.append([ch, "", False, ""])
    return units


def _deva_word(word):
    units = _units(word)
    # schwa deletion: the inherent 'a' is silent at the end of a word and
    # in the context  V C(a) C V  (कितना -> kitnaa, आजचे -> aajche)
    if units and units[-1][2] is True and not units[-1][3] and len(units) > 1:
        units[-1][1] = ""
    for i in range(1, len(units) - 1):
        u = units[i]
        if u[2] is not True or u[3] or not u[0]:
            continue
        prev_has_vowel = bool(units[i - 1][1])
        nxt = units[i + 1]
        next_has_vowel = bool(nxt[1]) and bool(nxt[0])
        if prev_has_vowel and next_has_vowel:
            u[1] = ""
    return "".join(c + v + s for c, v, _, s in units)


_DEVA_RUN = re.compile(r"[ऀ-ॿ]+")


def transliterate(text):
    """Devanagari -> simple Roman. Non-Devanagari characters pass through."""
    text = unicodedata.normalize("NFC", text)
    return _DEVA_RUN.sub(lambda m: _deva_word(m.group(0)), text)


# --------------------------------------------------------------------------
# Phonetic key
# --------------------------------------------------------------------------
_PHONETIC_RULES = [
    (re.compile(r"chh"), "c"), (re.compile(r"ch"), "c"),
    (re.compile(r"ksh"), "ks"), (re.compile(r"dny|gy(?=a)"), "gn"),
    (re.compile(r"ph"), "f"), (re.compile(r"sh"), "s"),
    (re.compile(r"([kgtdpbj])h"), r"\1"),          # aspirates: kh gh th dh ph bh jh
    (re.compile(r"z"), "j"), (re.compile(r"w"), "v"), (re.compile(r"q"), "k"),
    (re.compile(r"x"), "ks"), (re.compile(r"ck"), "k"),
    (re.compile(r"ee|ii|ie|ey$"), "i"), (re.compile(r"oo|uu"), "u"),
    (re.compile(r"aa"), "a"), (re.compile(r"ai"), "e"), (re.compile(r"au"), "o"),
    (re.compile(r"y$"), "i"),
    (re.compile(r"(.)\1+"), r"\1"),                # doubled letters
]


def phonetic(token):
    """Phonetic key of one Roman token (already lower case)."""
    key = token
    for pattern, repl in _PHONETIC_RULES:
        key = pattern.sub(repl, key)
    # final 'h' after a vowel is mostly silent in romanised Marathi/Hindi
    # ("dudhh", "subah" -> "subah" stays: only strip 'hh' handled above)
    if len(key) > 3 and key.endswith("a") and key[-2] not in "aeiou":
        # schwa at the end: "dudha" ~ "dudh", "patila" (rare) ~ "patil"
        key = key[:-1]
    return key


# --------------------------------------------------------------------------
# Tokenisation
# --------------------------------------------------------------------------
_TOKEN = re.compile(
    r"\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{1,2}[.-]\d{1,2}[.-]\d{2,4}"
    r"|₹|[0-9]+(?:[.,][0-9]+)*|[a-zऀ-ॿ]+", re.I)
_SPACES = re.compile(r"\s+")


def clean(text):
    """NFC, lower case, ASCII digits, collapsed whitespace."""
    text = unicodedata.normalize("NFC", str(text or ""))
    text = text.translate(_DEV_DIGITS)
    # zero-width joiners / non-joiners appear in copied Marathi text
    text = text.replace("‍", "").replace("‌", "").replace("﻿", "")
    return _SPACES.sub(" ", text).strip().lower()


def tokens(text):
    """Raw tokens (Devanagari kept), in order."""
    return _TOKEN.findall(clean(text))


def roman_tokens(text):
    """Tokens with Devanagari transliterated to Roman."""
    return [transliterate(t) if DEVANAGARI.search(t) else t for t in tokens(text)]


def phonetic_tokens(text):
    return [phonetic(t) if not t[0].isdigit() and t != "₹" else t for t in roman_tokens(text)]


def phonetic_text(text):
    """One string for vector retrieval: phonetic keys joined by spaces."""
    return " ".join(phonetic_tokens(text))


# --------------------------------------------------------------------------
# Edit distance (small strings; early exit above `limit`)
# --------------------------------------------------------------------------
def levenshtein(a, b, limit=None):
    """Optimal-string-alignment distance: insert, delete, substitute and
    swap of two neighbouring letters ("mlik" -> "milk") each cost 1."""
    if a == b:
        return 0
    if limit is not None and abs(len(a) - len(b)) > limit:
        return limit + 1
    la, lb = len(a), len(b)
    prev2 = None
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        best = i
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            v = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if prev2 is not None and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                v = min(v, prev2[j - 2] + 1)
            cur[j] = v
            if v < best:
                best = v
        if limit is not None and best > limit:
            return limit + 1
        prev2, prev = prev, cur
    return prev[lb]


def similarity(a, b):
    """1.0 for identical strings, 0.0 for nothing in common."""
    if not a and not b:
        return 1.0
    longest = max(len(a), len(b))
    return 1.0 - levenshtein(a, b) / longest


def script_of(text):
    """'deva', 'latin' or 'mixed' (by letter counts)."""
    dev = len(DEVANAGARI.findall(text))
    lat = len(re.findall(r"[A-Za-z]", text))
    if dev and dev >= lat:
        return "deva"
    if lat and not dev:
        return "latin"
    return "mixed" if dev else "latin"
