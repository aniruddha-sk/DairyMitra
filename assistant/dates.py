"""
Date and date-range understanding (Asia/Kolkata calendar days).

Supported, in Marathi / Hindi / English, Devanagari or Roman:
  today, yesterday, day before yesterday, N days ago, weekday names,
  this / last week, this / last month, this / last year, last N days,
  explicit dates (15/11/2026, 15-11, 2026-11-15, 15 Nov, 15 नोव्हेंबर 2026,
  15 tarikh), month names ("November", "ऑक्टोबर महिना") and ranges
  ("1 te 15 nov", "1 se 10 tarikh", "from 1/11 to 10/11").

Hindi "kal" means both yesterday and tomorrow; DairyPro data only exists for
the past, so it is read as yesterday. A date in the future is flagged so the
assistant can say that no records can exist yet.
"""
import calendar
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from .normalize import phonetic, transliterate, DEVANAGARI

MAX_RANGE_DAYS = 366

_MONTHS = {
    1: ["january", "jan", "janevari", "janewari", "january", "जानेवारी", "जनवरी", "janvari"],
    2: ["february", "feb", "febru", "februari", "phebruvari", "फेब्रुवारी", "फ़रवरी", "फरवरी",
        "farvari"],
    3: ["march", "मार्च", "march"],
    4: ["april", "apr", "एप्रिल", "अप्रैल", "aprail", "epril"],
    5: ["may", "मे", "मई", "mai"],
    6: ["june", "jun", "जून"],
    7: ["july", "jul", "जुलै", "जुलाई", "julai", "julay"],
    8: ["august", "aug", "ऑगस्ट", "अगस्त", "ogast", "agast", "augest"],
    9: ["september", "sep", "sept", "सप्टेंबर", "सितंबर", "सितम्बर", "saptembar", "sitambar"],
    10: ["october", "oct", "ऑक्टोबर", "अक्टूबर", "aktubar", "octobar", "oktobar"],
    11: ["november", "nov", "नोव्हेंबर", "नवंबर", "नवम्बर", "novembar", "navambar",
         "novhembar"],
    12: ["december", "dec", "डिसेंबर", "दिसंबर", "दिसम्बर", "disembar", "disambar",
         "decembar"],
}
# Words that are months only next to a number or a year (may / मे / mai are
# also ordinary words: "may I", Marathi "मे" = May but Hindi "में" = in)
_AMBIGUOUS_MONTH_KEYS = {"ma", "mai", "me", "may", "mar", "jun", "jul", "dec", "sep"}

_WEEKDAYS = {
    0: ["monday", "mon", "somvar", "somwar", "सोमवार"],
    1: ["tuesday", "tue", "mangalvar", "mangalwar", "मंगळवार", "मंगलवार"],
    2: ["wednesday", "wed", "budhvar", "budhwar", "बुधवार"],
    3: ["thursday", "thu", "guruvar", "guruwar", "गुरुवार", "brihaspativar", "बृहस्पतिवार"],
    4: ["friday", "fri", "shukravar", "shukrawar", "शुक्रवार"],
    5: ["saturday", "sat", "shanivar", "shaniwar", "शनिवार"],
    6: ["sunday", "sun", "ravivar", "raviwar", "रविवार", "itvar", "इतवार"],
}

_RANGE_WORDS = {"to", "te", "ते", "se", "से", "till", "until", "upto", "tak", "तक", "paryant",
                "पर्यंत", "parynt", "through", "and", "ani", "aani", "आणि", "aur", "और", "-", "va",
                "व"}
_FROM_WORDS = {"from", "pasun", "पासून", "paasun", "since", "between"}
_TARIKH = {"tarikh", "tarkh", "tareekh", "tarikhela", "tarkhela", "तारीख", "तारखेला",
           "तारखेचा", "तारखेचे", "तारीखको", "tarikhko", "th", "st", "nd", "rd", "date"}


def _keyset(words):
    out = set()
    for w in words:
        roman = transliterate(w) if DEVANAGARI.search(w) else w
        out.add(phonetic(roman))
    return out


_MONTH_KEYS = {}
for _n, _words in _MONTHS.items():
    for _k in _keyset(_words):
        _MONTH_KEYS[_k] = _n
_WEEKDAY_KEYS = {}
for _n, _words in _WEEKDAYS.items():
    for _k in _keyset(_words):
        _WEEKDAY_KEYS[_k] = _n
_RANGE_KEYS = _keyset(_RANGE_WORDS)
_FROM_KEYS = _keyset(_FROM_WORDS)
_TARIKH_KEYS = _keyset(_TARIKH)


@dataclass
class DateSpec:
    start: date
    end: date
    kind: str                 # today, yesterday, day_before, date, range, month, week, ...
    params: dict = field(default_factory=dict)

    @property
    def single_day(self):
        return self.start == self.end

    def as_dict(self):
        return {"start": self.start.isoformat(), "end": self.end.isoformat(), "kind": self.kind,
                **({"params": self.params} if self.params else {})}

    @classmethod
    def from_dict(cls, d):
        return cls(date.fromisoformat(d["start"]), date.fromisoformat(d["end"]), d["kind"],
                   dict(d.get("params") or {}))


@dataclass
class DateParse:
    specs: list = field(default_factory=list)
    used: set = field(default_factory=set)
    future: bool = False
    too_long: bool = False
    invalid: bool = False

    @property
    def first(self):
        return self.specs[0] if self.specs else None


def _month_bounds(year, month):
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _safe_date(year, month, day):
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _year_of(token):
    if re.fullmatch(r"\d{4}", token):
        y = int(token)
        return y if 2000 <= y <= 2100 else None
    if re.fullmatch(r"\d{2}", token):
        return 2000 + int(token)
    return None


def _day_of(token):
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?", token)
    if m:
        d = int(m.group(1))
        return d if 1 <= d <= 31 else None
    return None


_NUMERIC = re.compile(
    r"(?:(\d{4})-(\d{1,2})-(\d{1,2})|(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?"
    r"|(\d{1,2})[.-](\d{1,2})[.-](\d{2,4}))")


def parse(text_tokens, keys, concepts_per_token, today):
    """text_tokens: Roman tokens (raw strings incl. punctuation-free numbers);
    keys: phonetic keys; concepts_per_token: list of concept sets."""
    result = DateParse()
    n = len(keys)

    def has(i, concept):
        return 0 <= i < n and concept in concepts_per_token[i]

    def add(spec, *idx):
        result.specs.append(spec)
        result.used.update(i for i in idx if i is not None)

    # ---------------------------------------------------------- explicit dates
    i = 0
    explicit = []      # (index_start, index_end, date, has_month_word)
    while i < n:
        tok = text_tokens[i]
        # numeric date written as one token: 15/11/2026, 15-11, 2026-11-15
        m = _NUMERIC.fullmatch(tok)
        if m:
            if m.group(1):
                d = _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            elif m.group(4):
                y = _year_of(m.group(6)) if m.group(6) else today.year
                d = _safe_date(y, int(m.group(5)), int(m.group(4)))
                if d and not m.group(6) and d > today:
                    d = _safe_date(y - 1, int(m.group(5)), int(m.group(4)))
            else:
                d = _safe_date(_year_of(m.group(9)) or today.year, int(m.group(8)), int(m.group(7)))
            if d:
                explicit.append((i, i, d, True))
            else:
                result.invalid = True
            i += 1
            continue
        day = _day_of(tok)
        # "15 nov [2026]" / "15 tarikh"
        if day is not None:
            j = i + 1
            if j < n and keys[j] in _TARIKH_KEYS:
                j += 1
            if j < n and keys[j] in _MONTH_KEYS:
                month = _MONTH_KEYS[keys[j]]
                year = None
                if j + 1 < n:
                    year = _year_of(text_tokens[j + 1]) if re.fullmatch(r"\d{4}", text_tokens[j + 1]) else None
                y = year or today.year
                d = _safe_date(y, month, day)
                if d and not year and d > today:
                    d = _safe_date(y - 1, month, day)
                if d:
                    explicit.append((i, j + (1 if year else 0), d, True))
                else:
                    result.invalid = True
                i = j + (2 if year else 1)
                continue
            if j > i + 1 or (j < n and keys[j] in _TARIKH_KEYS):
                # "15 tarikh" without a month: this month (or the last one)
                d = _safe_date(today.year, today.month, day)
                if d is None or d > today:
                    prev = (today.replace(day=1) - timedelta(days=1))
                    d = _safe_date(prev.year, prev.month, day)
                if d:
                    explicit.append((i, j - 1, d, False))
                i = j
                continue
        # "nov 15 [2026]"
        if keys[i] in _MONTH_KEYS and i + 1 < n and _day_of(text_tokens[i + 1]):
            month = _MONTH_KEYS[keys[i]]
            day = _day_of(text_tokens[i + 1])
            year = _year_of(text_tokens[i + 2]) if i + 2 < n and re.fullmatch(r"\d{4}", text_tokens[i + 2]) else None
            y = year or today.year
            d = _safe_date(y, month, day)
            if d and not year and d > today:
                d = _safe_date(y - 1, month, day)
            if d:
                explicit.append((i, i + (2 if year else 1), d, True))
                i += 3 if year else 2
                continue
        i += 1

    # ranges between explicit dates / bare numbers: "1 te 15 nov", "1/11 to 10/11"
    if explicit:
        merged = []
        k = 0
        while k < len(explicit):
            s_i, s_j, s_d, _ = explicit[k]
            if k + 1 < len(explicit):
                e_i, e_j, e_d, _ = explicit[k + 1]
                between = set(keys[s_j + 1:e_i])
                if between and between <= (_RANGE_KEYS | _TARIKH_KEYS):
                    start, end = min(s_d, e_d), max(s_d, e_d)
                    merged.append((s_i, e_j, start, end))
                    k += 2
                    continue
            merged.append((s_i, s_j, s_d, s_d))
            k += 1
        for s_i, e_j, start, end in merged:
            # a bare day before a range connector: "1 te 15 nov"
            if start == end and s_i >= 2 and keys[s_i - 1] in _RANGE_KEYS and _day_of(text_tokens[s_i - 2]):
                first = _safe_date(start.year, start.month, _day_of(text_tokens[s_i - 2]))
                if first and first <= start:
                    add(DateSpec(first, end, "range"), *range(s_i - 2, e_j + 1))
                    continue
            if start == end:
                add(DateSpec(start, end, "date"), *range(s_i, e_j + 1))
            else:
                add(DateSpec(start, end, "range"), *range(s_i, e_j + 1))

    # -------------------------------------------------- month names alone
    for i in range(n):
        if i in result.used or keys[i] not in _MONTH_KEYS:
            continue
        year = _year_of(text_tokens[i + 1]) if i + 1 < n and re.fullmatch(r"\d{4}", text_tokens[i + 1]) else None
        month_word_near = has(i + 1, "MONTH") or has(i - 1, "MONTH")
        if keys[i] in _AMBIGUOUS_MONTH_KEYS and not year and not month_word_near:
            continue
        month = _MONTH_KEYS[keys[i]]
        y = year or (today.year if month <= today.month else today.year - 1)
        start, end = _month_bounds(y, month)
        add(DateSpec(start, min(end, max(today, start)), "month", {"month": month, "year": y}),
            i, i + 1 if year else None, i + 1 if has(i + 1, "MONTH") else None,
            i - 1 if has(i - 1, "MONTH") else None)

    # ------------------------------------------------------- relative words
    for i in range(n):
        if i in result.used:
            continue
        c = concepts_per_token[i]
        if "TODAY" in c and not has(i - 1, "LAST"):
            add(DateSpec(today, today, "today"), i)
        elif "DAY_BEFORE" in c:
            d = today - timedelta(days=2)
            add(DateSpec(d, d, "day_before"), i)
        elif "YESTERDAY" in c:
            d = today - timedelta(days=1)
            add(DateSpec(d, d, "yesterday"), i)
        elif "TOMORROW" in c:
            result.future = True
            result.used.add(i)
        elif keys[i] in _WEEKDAY_KEYS:
            wd = _WEEKDAY_KEYS[keys[i]]
            back = (today.weekday() - wd) % 7
            if has(i - 1, "LAST") and back == 0:
                back = 7
            d = today - timedelta(days=back)
            add(DateSpec(d, d, "weekday", {"weekday": wd}), i, i - 1 if has(i - 1, "LAST") else None)

    # "last N days" / "magil N divas" / "N divsapurvi" / "N din pehle"
    for i in range(n):
        if i in result.used or not re.fullmatch(r"\d{1,3}", text_tokens[i]):
            continue
        num = int(text_tokens[i])
        if not (1 <= num <= 400):
            continue
        word = keys[i + 1] if i + 1 < n else ""
        if has(i + 1, "DAY_WORD") or word.startswith(("divas", "divs", "dvas")):
            ago = "pur" in word or has(i + 2, "LAST")
            if ago:
                d = today - timedelta(days=num)
                add(DateSpec(d, d, "days_ago", {"n": num}), i, i + 1,
                    i + 2 if has(i + 2, "LAST") else None)
            else:
                if num > MAX_RANGE_DAYS:
                    result.too_long = True
                    continue
                add(DateSpec(today - timedelta(days=num - 1), today, "last_days", {"n": num}),
                    i - 1 if has(i - 1, "LAST") else None, i, i + 1)
        elif has(i + 1, "WEEK") and has(i - 1, "LAST"):
            add(DateSpec(today - timedelta(days=7 * num - 1), today, "last_days", {"n": 7 * num}),
                i - 1, i, i + 1)
        elif has(i + 1, "MONTH") and has(i - 1, "LAST"):
            days = min(31 * num, MAX_RANGE_DAYS)
            add(DateSpec(today - timedelta(days=days - 1), today, "last_days", {"n": days}),
                i - 1, i, i + 1)

    # ---------------------------------------------- week / month / year
    for i in range(n):
        if i in result.used:
            continue
        c = concepts_per_token[i]
        last = has(i - 1, "LAST") or has(i + 1, "LAST") and not has(i + 2, "DAY_WORD")
        if "MONTH" in c:
            if last:
                prev = today.replace(day=1) - timedelta(days=1)
                start, end = _month_bounds(prev.year, prev.month)
                add(DateSpec(start, end, "last_month", {"month": prev.month, "year": prev.year}),
                    i, i - 1 if has(i - 1, "LAST") else i + 1)
            else:
                add(DateSpec(today.replace(day=1), today, "this_month",
                             {"month": today.month, "year": today.year,
                              **({} if has(i - 1, "THIS") else {"bare": True})}), i,
                    i - 1 if has(i - 1, "THIS") else None)
        elif "WEEK" in c:
            monday = today - timedelta(days=today.weekday())
            if last:
                add(DateSpec(monday - timedelta(days=7), monday - timedelta(days=1), "last_week"),
                    i, i - 1 if has(i - 1, "LAST") else i + 1)
            else:
                add(DateSpec(monday, today, "this_week", {} if has(i - 1, "THIS") else {"bare": True}),
                    i, i - 1 if has(i - 1, "THIS") else None)
        elif "YEAR" in c:
            if last:
                y = today.year - 1
                add(DateSpec(date(y, 1, 1), date(y, 12, 31), "last_year", {"year": y}),
                    i, i - 1 if has(i - 1, "LAST") else i + 1)
            else:
                add(DateSpec(date(today.year, 1, 1), today, "this_year",
                             {"year": today.year, **({} if has(i - 1, "THIS") else {"bare": True})}),
                    i, i - 1 if has(i - 1, "THIS") else None)

    # ------------------------------------------------------- validation
    # "monthly report for last month": the bare word only counts when no
    # explicit period was given
    if any(not s.params.get("bare") for s in result.specs):
        result.specs = [s for s in result.specs if not s.params.get("bare")]
    for s in result.specs:
        s.params.pop("bare", None)
    kept = []
    for spec in result.specs:
        if spec.start > today:
            result.future = True
            continue
        if spec.end > today:
            spec.end = today
        if (spec.end - spec.start).days + 1 > MAX_RANGE_DAYS:
            result.too_long = True
            continue
        kept.append(spec)
    # identical specs (e.g. "aaj" twice) are kept once, order preserved
    seen, unique = set(), []
    for s in kept:
        key = (s.start, s.end)
        if key not in seen:
            seen.add(key)
            unique.append(s)
    result.specs = unique
    return result
