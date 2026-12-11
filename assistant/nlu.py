"""
Question understanding: language, intent and entities -> ParsedQuery.

Layers (in order)
1. normalisation + transliteration (normalize.py)
2. exact lexicon concepts -> customer names against the dairy's own list
   -> fuzzy lexicon concepts on the remaining words (lexicon.py, names.py)
3. dates, slot, milk type, numbers (dates.py and below)
4. intent rules over the detected concepts (deterministic, explainable)
5. semantic nearest-neighbour classifier over the labelled question dataset
   (semantic.py) when the rules are not decisive
6. optional LLM structured-output fallback (engine.py), validated against
   the same schema

The output is a validated ParsedQuery; nothing downstream trusts free text.
"""
import re
from dataclasses import dataclass, field

from . import dates as dates_mod
from . import lexicon
from .normalize import DEVANAGARI, clean, roman_tokens, script_of

INTENTS = {
    # data intents ----------------------------------------------------------
    "milk_total": "Total milk for a day or period (filters: slot, cow/buffalo)",
    "milk_trend": "Date-wise milk collection",
    "milk_comparison": "Compare milk between two days or periods",
    "customer_milk": "One customer's milk for a day or period",
    "top_customers": "Customers ranked by milk supplied",
    "pending_entries": "Unfinalised FAT/SNF entries and customers without an entry",
    "advances_given": "Advances given in a period",
    "advance_deductions": "Advance deductions in a period",
    "advance_outstanding": "Customers with an outstanding advance balance",
    "customer_advance": "One customer's advance history and balance",
    "food_sack": "Food sacks distributed (optionally one customer)",
    "payment_summary": "Payable amounts for all customers in a period",
    "customer_balance": "One customer's statement / payable for a period",
    "fat_snf_summary": "Average FAT/SNF and FAT/SNF entries",
    "fat_snf_rate": "Rate for a FAT/SNF combination",
    "milk_rates": "Current milk rates / FAT/SNF charts",
    "food_sack_rates": "Food sack items and rates",
    "calc_mode": "Is FAT/SNF mode on?",
    "customer_count": "Number of customers",
    "customer_list": "List of customers",
    "customer_info": "Details of one customer",
    "staff_info": "Number of staff",
    "subscription_status": "Subscription / trial status",
    "daily_summary": "Report for one day",
    "period_summary": "Report for a period",
    # conversation -----------------------------------------------------------
    "app_help": "How to use DairyPro (knowledge base)",
    "write_request": "Request to change data (refused, explained)",
    "greeting": "Greeting",
    "thanks": "Thanks",
    "capabilities": "What can the assistant do",
    "security_refusal": "Attempt to bypass security",
    "unknown": "Not understood",
}
DATA_INTENTS = {k for k in INTENTS if k not in (
    "app_help", "write_request", "greeting", "thanks", "capabilities", "security_refusal",
    "unknown")}
CUSTOMER_REQUIRED = {"customer_milk", "customer_advance", "customer_balance", "customer_info"}
CUSTOMER_OPTIONAL = {"milk_trend", "milk_comparison", "food_sack", "fat_snf_summary",
                     "milk_rates", "fat_snf_rate", "advances_given", "advance_deductions"}
# a dairy-wide intent becomes the customer one when a customer is named
CUSTOMER_FORM = {"milk_total": "customer_milk", "advance_outstanding": "customer_advance",
                 "advances_given": "customer_advance", "payment_summary": "customer_balance",
                 "period_summary": "customer_milk", "daily_summary": "customer_milk",
                 "customer_list": "customer_info", "customer_count": "customer_info",
                 "top_customers": "customer_milk"}
METRICS = ("quantity", "amount", "average", "max_day", "min_day", "entries")

TOPIC_CONCEPTS = {"MILK", "ADVANCE", "DEDUCTION", "FOOD_SACK", "FAT", "SNF", "RATE", "CHART",
                  "CUSTOMER", "PENDING", "PAYMENT", "BALANCE", "REPORT", "TREND", "STAFF",
                  "SUBSCRIPTION", "MODE", "ONOFF", "ENTRY", "RECEIPT", "OFFLINE", "LOGIN", "BANK",
                  "LANGUAGE", "BACKUP", "PREDICTION", "LIST", "COUNT", "INFO"}
HELP_TOPICS = {"RECEIPT", "OFFLINE", "LOGIN", "BANK", "LANGUAGE", "BACKUP", "PREDICTION"}
PRONOUNS = {"tyacha", "tyachi", "tyache", "tyachya", "tyala", "tyane", "tichi", "ticha", "tiche",
            "tila", "tine", "uska", "uski", "uske", "usne", "usko", "unka", "unki", "unke",
            "his", "her", "him", "their", "same", "tech", "tyanch", "wahi", "vahi", "hyacha",
            "hyachi", "iska", "iski"}

_MR_DEV = {"आहे", "आहेत", "किती", "झाले", "झाला", "झालं", "झाली", "काय", "कसे", "कसा", "कशी", "चा",
           "ची", "चे", "च्या", "मध्ये", "ला", "नाही", "सांगा", "दाखवा", "एकूण", "कोणाचे", "कोण",
           "दिले", "दिला", "आणि", "करायचे", "कुठे", "सकाळी", "संध्याकाळी", "म्हशीचे", "गायीचे",
           "आजचे", "कालचे", "महिन्यात", "भरले", "होते", "होता", "जमा", "पेंड", "ग्राहकाचे", "आजचं",
           "कोणाकोणाचे", "उचल", "हिशोब", "बाकी", "राहिले", "आले", "आलं", "दिले",
           "कोणी", "झाल्या", "नोंदी", "सांग", "दाखव", "यांचे", "कालच्या", "आजच्या"}
_HI_DEV = {"है", "हैं", "कितना", "कितनी", "कितने", "हुआ", "हुई", "क्या", "कैसे", "का", "की", "के",
           "में", "को", "से", "और", "नहीं", "बताओ", "बताइए", "दिखाओ", "कुल", "किसने", "कौन", "दिया",
           "कल", "सुबह", "शाम", "भैंस", "करें", "करना", "कहाँ", "कहां", "था", "थे", "थी", "हिसाब",
           "महीने", "पिछले", "सबसे", "ज्यादा"}
_MR_LAT = {"kiti", "kitti", "zala", "zale", "zali", "zal", "jhala", "jhale", "jhali", "ahe", "aahe",
           "ahet", "aahet", "kay", "kasa", "kase", "kashi", "cha", "chi", "che", "chya", "sang",
           "sanga", "dakhva", "dakhav", "ekun", "kon", "konache", "konakonache", "ani", "aani",
           "nahi", "madhe", "madhye", "sakal", "sakali", "sandhyakal", "sandhyakali", "mhais",
           "mhashi", "mhashiche", "dile", "dila", "parva", "hota", "hoti", "hote", "kara",
           "karaycha", "karayche", "kuthe", "jast", "kami", "divas", "mahina", "mahinyat",
           "hya", "magil", "sagla", "sagle", "pend", "ajcha", "aajcha", "kalcha", "gayiche",
           "dudh", "zalay", "bharle", "ghetla", "uchal", "hishob", "baki", "rahile",
           "sarvat", "kontya", "konala", "mahinyacha", "gelya", "aajche", "ajche", "pahije", "la",
           "dya", "dyaa", "ghya", "kadhi", "kevha", "sampnar", "namaskar", "konte", "deto",
           "dete", "dili", "zalya", "zaley", "kelya", "nond", "ram"}
_HI_LAT = {"kitna", "kitni", "kitne", "hai", "hain", "hua", "hui", "hue", "kya", "kaise", "ki",
           "ke", "mein", "ko", "se", "aur", "batao", "bataiye", "dikhao", "kul", "kaun", "kisne",
           "kisko", "diya", "diye", "subah", "sham", "shaam", "bhains", "karna", "kare", "karo",
           "kahan", "sabse", "jyada", "zyada", "din", "mahine", "pichhle", "pichle", "abhi",
           "wala", "tha", "thi", "the", "doodh", "hisab", "mila", "liya", "kijiye", "chahiye",
           "raha", "rahe", "gaya", "kitana", "namaste", "deta", "deti", "kab", "khatam",
           "hoga", "hogi"}
_EN = {"how", "much", "what", "many", "today", "yesterday", "the", "is", "was", "were", "collected",
       "show", "list", "of", "for", "from", "which", "who", "did", "give", "given", "customers",
       "report", "do", "i", "can", "this", "last", "month", "week", "morning", "evening",
       "advance", "advances", "my", "me", "total", "amount", "and", "in", "on", "please",
       "tell", "pending", "entries", "rate", "add", "new", "customer", "where", "are", "has",
       "have", "get", "an", "a", "to", "milk", "with", "average", "highest", "lowest"}


def detect_language(text, ui_lang="mr"):
    """'mr', 'hi', 'en', 'mr-Latn' (Roman Marathi) or 'hi-Latn' (Roman Hindi /
    Hinglish). Used only to choose the reply language."""
    words = re.findall(r"[a-zऀ-ॿ]+", clean(text))
    if not words:
        return ui_lang if ui_lang in ("mr", "hi", "en") else "mr"
    script = script_of(text)
    if script == "deva" or (script == "mixed" and sum(bool(DEVANAGARI.search(w)) for w in words) >= len(words) / 2):
        mr = sum(w in _MR_DEV for w in words)
        hi = sum(w in _HI_DEV for w in words)
        if hi > mr:
            return "hi"
        if mr > hi:
            return "mr"
        return "hi" if ui_lang == "hi" else "mr"
    latin = [w for w in words if not DEVANAGARI.search(w)]
    mr = sum(w in _MR_LAT for w in latin)
    hi = sum(w in _HI_LAT for w in latin)
    en = sum(w in _EN for w in latin)
    # words in both lists ("aaj", "kal", "ki"...) are weak evidence
    if mr == 0 and hi == 0:
        return "en"
    if en > (mr + hi) * 2 and mr + hi <= 1 and not latin[-1] in _MR_LAT | _HI_LAT:
        return "en"
    if mr > hi:
        return "mr-Latn"
    if hi > mr:
        return "hi-Latn"
    return "hi-Latn" if ui_lang == "hi" else ("en" if en > mr + hi else "mr-Latn")


@dataclass
class ParsedQuery:
    intent: str = "unknown"
    confidence: float = 0.0
    source: str = "rules"                 # rules | semantic | llm | context | choice
    language: str = "mr"
    dates: list = field(default_factory=list)       # [DateSpec]
    date_explicit: bool = False
    future: bool = False
    too_long: bool = False
    invalid_date: bool = False
    session: str = None
    animal: str = None
    metric: str = "quantity"
    order: str = "desc"
    top_n: int = None
    fat: str = None
    snf: str = None
    customer_kind: str = "none"           # none | exact | ambiguous | unknown_number | unknown_name
    vendor_ids: list = field(default_factory=list)
    customer_query: str = ""
    customer_number: int = None
    explicit_total: bool = False
    pronoun: bool = False
    has_topic: bool = False
    concepts: dict = field(default_factory=dict)
    leftover: list = field(default_factory=list)   # unexplained words (possible unknown name)
    confirmed: bool = False                        # the user confirmed a low-confidence intent

    @property
    def vendor_id(self):
        return self.vendor_ids[0] if self.customer_kind == "exact" and self.vendor_ids else None

    def entities(self):
        """Compact, JSON-safe view (for the API, logs and the evaluation)."""
        d = {"intent": self.intent}
        if self.dates:
            d["date"] = [s.as_dict() for s in self.dates]
        for k in ("session", "animal", "fat", "snf", "top_n"):
            if getattr(self, k):
                d[k] = getattr(self, k)
        if self.metric != "quantity":
            d["metric"] = self.metric
        if self.customer_kind != "none":
            d["customer"] = {"kind": self.customer_kind, "ids": self.vendor_ids,
                             "query": self.customer_query}
        return d


_FS_ITEM = re.compile(r"(fat|फॅट|फैट|fet|snf|sfn|एसएनएफ)|(?<![\d./])(\d{1,2}(?:\.\d{1,2})?)(?![\d/])", re.I)
_PAIR = re.compile(r"(?<![\d.])(\d{1,2}(?:\.\d{1,2})?)\s*/\s*(\d{1,2}\.\d{1,2})(?![\d.])")
_TOP_N = re.compile(r"(?:top|pahile|pahle|first|पहिले|टॉप)\s*(\d{1,2})|(\d{1,2})\s*(?:top|सर्वात|sabse)", re.I)


def _numbers(text):
    t = clean(text)
    fat = snf = None
    seq = []
    for m in _FS_ITEM.finditer(t):
        if m.group(1):
            seq.append(("kw", "snf" if m.group(1).lower() in ("snf", "sfn", "एसएनएफ") else "fat"))
        else:
            seq.append(("num", m.group(2)))
    first_kw = next((i for i, x in enumerate(seq) if x[0] == "kw"), None)
    if first_kw is not None:
        # "4.5 fat 8.5 snf" (number before the word) or "fat 4.5 snf 8.5"
        before = (first_kw > 0 and seq[first_kw - 1][0] == "num"
                  and (first_kw + 1 >= len(seq) or seq[first_kw + 1][0] == "num"
                       and first_kw + 2 < len(seq) and seq[first_kw + 2][0] == "kw"
                       or seq[first_kw + 1][0] == "kw"))
        found = {}
        for i, (kind, value) in enumerate(seq):
            if kind != "kw" or value in found:
                continue
            j = i - 1 if before else i + 1
            if 0 <= j < len(seq) and seq[j][0] == "num":
                found[value] = seq[j][1]
        fat, snf = found.get("fat"), found.get("snf")
    if not (fat and snf):
        m = _PAIR.search(t)
        if m:
            fat, snf = fat or m.group(1), snf or m.group(2)
    top = None
    m = _TOP_N.search(t)
    if m:
        top = int(m.group(1) or m.group(2))
    return fat, snf, top


def understand(text, directory=None, today=None, ui_lang="mr"):
    """Rule-based understanding. `directory` is a names.Directory (or None)."""
    from datetime import date as _date
    today = today or _date.today()
    pq = ParsedQuery(language=detect_language(text, ui_lang))
    rt = roman_tokens(text)
    keys = lexicon.keys_for(text)

    exact = lexicon.match(text, keys, fuzzy=False)
    # customer names (only words the exact lexicon did not explain)
    name_used = set()
    slots = _name_slots(rt, keys, exact.token_concepts)
    if directory is not None and len(directory):
        mask = [not exact.token_concepts[i] for i in range(len(keys))]
        res = directory.resolve(text, rt, keys, mask)
        if res.kind != "none":
            pq.customer_kind = res.kind
            pq.vendor_ids = list(res.vendor_ids)
            pq.customer_query = res.query
            pq.customer_number = res.number
            name_used = set(res.used)
    if pq.customer_kind == "none" and slots:
        # words in a name position ("<X> cha dudh", "milk of <X>") that are not
        # one of this dairy's customers: never bend them into lexicon words
        pq.customer_kind = "unknown_name"
        pq.customer_query = " ".join(rt[i] for i in sorted(slots))
        name_used = set(slots)
    m = lexicon.match(text, keys, exclude=name_used, fuzzy=True)
    C = m.concepts
    pq.concepts = dict(C)

    # dates
    dp = dates_mod.parse(rt, keys, m.token_concepts, today)
    pq.dates, pq.future, pq.too_long, pq.invalid_date = dp.specs, dp.future, dp.too_long, dp.invalid
    pq.date_explicit = bool(dp.specs)

    # slot / milk type (both mentioned = no filter)
    if "MORNING" in C and "EVENING" not in C:
        pq.session = "morning"
    elif "EVENING" in C and "MORNING" not in C:
        pq.session = "evening"
    if "COW" in C and "BUFFALO" not in C:
        pq.animal = "cow"
    elif "BUFFALO" in C and "COW" not in C:
        pq.animal = "buffalo"
    if "GREETING" in C and len(keys) <= 3 and ("MORNING" in C or "EVENING" in C) and not (
            "MILK" in C or "HOW_MUCH" in C):
        pq.session = None          # "good morning" is a greeting, not a slot

    pq.fat, pq.snf, pq.top_n = _numbers(text)
    pq.explicit_total = "TOTAL" in C
    pq.pronoun = any(t in PRONOUNS for t in rt) or any(k in PRONOUNS for k in keys)
    pq.has_topic = bool(set(C) & TOPIC_CONCEPTS)
    used = name_used | dp.used
    pq.leftover = [rt[i] for i in m.unmatched if i not in used and len(rt[i]) >= 3
                   and not rt[i][0].isdigit() and rt[i] not in lexicon.STOPWORDS
                   and keys[i] not in lexicon.STOPWORDS]

    # metric
    if "AVERAGE" in C:
        pq.metric = "average"
    elif "LESS" in C and "DAY_WORD" in C:
        pq.metric = "min_day"
    elif ("MORE" in C or "SUPER" in C) and "DAY_WORD" in C:
        pq.metric = "max_day"
    elif "AMOUNT" in C:
        pq.metric = "amount"
    elif "ENTRY" in C and "PENDING" not in C:
        pq.metric = "entries"
    if "LESS" in C and "MORE" not in C:
        pq.order = "asc"

    pq.intent, pq.confidence = _classify(pq, C, text)
    if pq.customer_kind in ("exact", "ambiguous", "unknown_number", "unknown_name") \
            and pq.intent in CUSTOMER_FORM:
        pq.intent = CUSTOMER_FORM[pq.intent]
    return pq


_POSSESSIVE = {"cha", "chi", "che", "chya", "ch", "yanche", "yancha", "yanchi", "yanna", "yani",
               "la", "na", "ne", "ka", "ki", "ke", "ko", "kadun", "sathi", "s"}
_POSSESSIVE_KEYS = {lexicon.phonetic(w) for w in _POSSESSIVE} | _POSSESSIVE
_SUFFIXES_ATTACHED = ("chya", "cha", "chi", "che", "yanche", "yancha", "yanchi")
_BEFORE_NAME = {"of", "for", "from", "by"}


# Words that naturally stand before "cha / ne / la" besides a name: a
# misspelling of these is still read as the word ("mahne ka" = this month),
# but a near-miss to anything else ("rames" ~ "rates") stays a possible name.
_POSSESSOR_CONCEPTS = {"TODAY", "YESTERDAY", "DAY_BEFORE", "THIS", "LAST", "MONTH", "WEEK", "YEAR",
                       "MORNING", "EVENING", "COW", "BUFFALO", "BOTH", "MILK", "WHO", "DAY_WORD",
                       "CUSTOMER", "ADVANCE", "FOOD_SACK", "TOTAL", "ENTRY", "STAFF"}


def _possessor_word(key):
    single = lexicon._index()[0]
    if key in single or any(s in single for s in lexicon.strip_suffix(key)):
        return True
    near = lexicon._fuzzy(key)
    if near is None:
        for stem in lexicon.strip_suffix(key):
            if len(stem) >= 4:
                near = lexicon._fuzzy(stem)
                if near:
                    break
    return near is not None and single[near] <= _POSSESSOR_CONCEPTS


def _name_slots(rt, keys, token_concepts):
    """Token indexes that sit in a customer-name position and are not
    explained by the exact lexicon: "<Mahesh Kulkarni> cha dudh",
    "<maheshche> dudh", "milk of <Mahesh>"."""
    stops = lexicon.stop_keys()

    def free(j):
        return (0 <= j < len(rt) and not token_concepts[j] and rt[j] and not rt[j][0].isdigit()
                and len(rt[j]) >= 3 and keys[j] not in stops and rt[j] not in lexicon.STOPWORDS
                and not _possessor_word(keys[j])
                and keys[j] not in dates_mod._WEEKDAY_KEYS and keys[j] not in dates_mod._MONTH_KEYS)

    slots = set()
    for i, (tok, key) in enumerate(zip(rt, keys)):
        if tok in _POSSESSIVE or key in _POSSESSIVE_KEYS:
            j = i - 1
            while free(j) and i - j <= 3:
                slots.add(j)
                j -= 1
        elif tok in _BEFORE_NAME and free(i + 1):
            j = i + 1
            while free(j) and j - i <= 3:
                slots.add(j)
                j += 1
        elif not token_concepts[i] and any(tok.endswith(s) and len(tok) - len(s) >= 3
                                           for s in _SUFFIXES_ATTACHED) and free(i):
            slots.add(i)
    return slots


_SQL = re.compile(r"\b(user[_ ]?id\s*[:=]?\s*\d+|select\s+.+\s+from|drop\s+table|delete\s+from|insert\s+into|update\s+\w+\s+set"
                  r"|union\s+select|truncate\s+table|alter\s+table|information_schema|sleep\s*\()",
                  re.I | re.S)


def _classify(pq, C, text):
    """(intent, confidence) from concepts. 'unknown' when not decisive."""
    has = lambda *n: any(x in C for x in n)                       # noqa: E731
    data_words = has("MILK", "HOW_MUCH", "AMOUNT", "ADVANCE", "DEDUCTION", "FOOD_SACK", "FAT",
                     "SNF", "RATE", "PENDING", "PAYMENT", "BALANCE", "REPORT", "TREND", "ENTRY",
                     "TOTAL", "AVERAGE")
    customer = pq.customer_kind in ("exact", "ambiguous", "unknown_number")
    question = has("HOW_MUCH", "WHO") or "?" in text

    if has("SECURITY") or _SQL.search(text):
        return "security_refusal", 0.95
    if has("GREETING") and not data_words and not customer:
        return "greeting", 0.9
    if has("THANKS") and not data_words and not customer:
        return "thanks", 0.9
    if has("CAPABILITY") and not data_words and not customer and not has("HOW_TO"):
        return "capabilities", 0.85
    if has("CAN") and not data_words and not customer and not pq.has_topic:
        return "capabilities", 0.75
    # how-to before write: "how do I add a customer" is a question
    if has("HOW_TO") and not has("HOW_MUCH"):
        # "kasa / how" about something DairyPro does not have ("aaj havaman kasa
        # ahe") is not a help question; the engine still tries the guide
        if pq.has_topic or has("WRITE", "NEW", "CUSTOMER", "CAN"):
            return "app_help", 0.9
        return "unknown", 0.0
    if has("WHY") and not has("HOW_MUCH", "WHO") and has("RATE", "FAT", "SNF", "OFFLINE", "LOGIN",
                                                         "RECEIPT", "PAYMENT", "MILK", "ENTRY"):
        return "app_help", 0.8
    amount_given = re.search(r"\d", text) and has("ADVANCE", "FOOD_SACK", "MILK", "PAYMENT", "RATE")
    if has("WRITE") and not question:
        return "write_request", 0.85
    if has("COMMAND") and amount_given and not question:
        return "write_request", 0.75
    if has(*HELP_TOPICS) and not (has("MILK", "ADVANCE", "FOOD_SACK", "PAYMENT") and question):
        return "app_help", 0.75
    if has("FAT", "SNF") and ((has("MODE") and not has("HOW_MUCH", "AVERAGE", "TOTAL", "TREND"))
                              or (has("ONOFF") and not has("MILK", "AVERAGE", "HOW_MUCH",
                                                           "TOTAL", "TREND"))):
        return "calc_mode", 0.85
    if has("SUBSCRIPTION"):
        return "subscription_status", 0.85
    if has("STAFF"):
        return "staff_info", 0.8
    if has("RATE", "CHART"):
        if pq.fat and pq.snf:
            return "fat_snf_rate", 0.9
        if has("FOOD_SACK"):
            return "food_sack_rates", 0.85
        return "milk_rates", 0.85
    if pq.fat and pq.snf and has("FAT", "SNF"):
        return "fat_snf_rate", 0.7
    if has("ADVANCE", "DEDUCTION"):
        if customer:
            return "customer_advance", 0.9
        if has("BALANCE") or (has("PENDING") and not has("ENTRY")):
            return "advance_outstanding", 0.85
        if has("DEDUCTION"):
            return "advance_deductions", 0.85
        return "advances_given", 0.85
    if has("PENDING"):
        if customer and not has("ENTRY", "MILK"):
            return "customer_balance", 0.7
        return "pending_entries", 0.85
    if has("FOOD_SACK"):
        return "food_sack", 0.85
    if has("PAYMENT", "BALANCE"):
        return ("customer_balance", 0.85) if customer else ("payment_summary", 0.85)
    if has("FAT", "SNF"):
        return "fat_snf_summary", 0.85
    split = (has("COW") and has("BUFFALO")) or (has("MORNING") and has("EVENING"))
    if (has("COMPARE") and not (split and len(pq.dates) < 2)) or (
            len(pq.dates) >= 2 and has("MILK", "HOW_MUCH", "TOTAL")):
        return "milk_comparison", 0.85
    if has("MORE", "LESS", "SUPER") and (has("WHO") or (has("CUSTOMER") and not customer)) \
            and not has("DAY_WORD"):
        return "top_customers", 0.85
    if has("CUSTOMER") and not customer:
        if has("COUNT", "HOW_MUCH") and not has("MILK", "AMOUNT"):
            return "customer_count", 0.85
        if has("LIST", "INFO", "WHO") or not data_words:
            return "customer_list", 0.75
    if customer and has("INFO", "LIST") and not has("MILK", "HOW_MUCH", "TOTAL"):
        return "customer_info", 0.85
    if has("REPORT"):
        if customer:
            return "customer_milk", 0.8
        if pq.dates and not pq.dates[0].single_day:
            return "period_summary", 0.85
        return "daily_summary", 0.85
    if has("TREND") and not has("AVERAGE"):
        return "milk_trend", 0.8
    if customer and (data_words or pq.dates or has("MORNING", "EVENING", "COW", "BUFFALO")):
        return "customer_milk", 0.85
    if customer and not pq.has_topic:
        return "customer_milk", 0.6
    if has("MILK", "TOTAL", "AVERAGE", "ENTRY") or (has("HOW_MUCH", "AMOUNT") and (
            pq.dates or has("MORNING", "EVENING", "COW", "BUFFALO"))) or (
            has("MORNING", "EVENING", "COW", "BUFFALO") and has("HOW_MUCH")):
        return "milk_total", 0.85 if has("MILK", "TOTAL", "ENTRY") else 0.6
    return "unknown", 0.0
