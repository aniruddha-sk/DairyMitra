"""
Multilingual DairyPro vocabulary.

Every concept lists the words people use for it in Marathi, Hindi and English
(Devanagari and Roman, common misspellings included). Variants are compared
through `normalize.phonetic`, so one entry such as "दूध" also covers "dudh",
"doodh" and "dudhh"; the fuzzy matcher additionally accepts one or two typing
mistakes on longer words.

Concept names are internal identifiers only (never shown to users).
"""
from functools import lru_cache

from .normalize import levenshtein, phonetic, roman_tokens, DEVANAGARI, transliterate

CONCEPTS = {
    # ------------------------------------------------------------------ data
    "MILK": ["milk", "milke", "mlk", "dudh", "doodh", "dood", "dudha", "दूध", "दुध", "दूधाचे",
             "दुधाचे", "दुधाचा", "dudhache", "dudhacha", "collection", "collections", "colection",
             "collecton", "kalekshan", "कलेक्शन", "संकलन", "sankalan", "जमा", "jama", "jma",
             "litre", "liter", "litres", "liters", "ltr", "ltrs", "लिटर", "litar", "milking"],
    "TOTAL": ["total", "totl", "totel", "टोटल", "ekun", "ekoon", "एकूण", "एकुण", "kul", "कुल",
              "sagla", "sagle", "saglya", "सगळे", "सगळा", "सगळ्या", "sum", "overall", "पूर्ण",
              "purn", "sab", "सब", "sara", "सारा", "milake", "मिलाकर"],
    "HOW_MUCH": ["kiti", "kitti", "किती", "kitna", "kitni", "kitne", "kitana", "कितना", "कितनी",
                 "कितने", "how much", "how many", "much", "quantity", "प्रमाण", "pramaan"],
    "AMOUNT": ["amount", "amt", "rakkam", "rakam", "रक्कम", "राशि", "rashi", "paise", "paisa",
               "पैसे", "पैसा", "rupaye", "rupees", "rupee", "rs", "रुपये", "रुपए", "₹", "money",
               "kimmat", "किंमत", "कीमत", "bill", "बिल", "value", "income", "उत्पन्न", "kamai",
               "कमाई", "earning", "earnings"],
    "ADVANCE": ["advance", "advanse", "advans", "advnce", "adv", "ॲडव्हान्स", "अॅडव्हान्स",
                "अॅडवान्स", "एडवांस", "एडवान्स", "uchal", "उचल", "agau", "आगाऊ", "udhar",
                "उधार", "loan", "लोन", "karj", "कर्ज"],
    "DEDUCTION": ["deduction", "deductions", "deduct", "deducted", "kapat", "kapaat", "कपात",
                  "kaapla", "kapli", "कापले", "कापली", "katauti", "कटौती", "kata", "kaata",
                  "काटा", "vasuli", "vasul", "वसूली", "वसुली", "recovery", "repaid", "parat",
                  "परत", "jama kela"],
    "FOOD_SACK": ["food sack", "foodsack", "food", "sack", "sacks", "sak", "pend", "पेंड",
                  "khadya", "खाद्य", "khady", "chara", "चारा", "pote", "पोते", "पोती", "bori",
                  "बोरी", "feed", "dana", "दाना", "pashukhadya", "पशुखाद्य", "bag", "bags",
                  "goni", "गोणी", "khurak", "खुराक"],
    "FAT": ["fat", "fatt", "fet", "फॅट", "फैट", "फट", "fats"],
    "SNF": ["snf", "एसएनएफ", "esenef", "sfn"],
    "RATE": ["rate", "rates", "ret", "dar", "दर", "dara", "bhav", "bhaav", "भाव", "price",
             "prices", "रेट", "rait", "per litre", "per liter"],
    "CHART": ["chart", "charts", "चार्ट", "table", "taktaa", "तक्ता"],
    "CUSTOMER": ["customer", "customers", "custmer", "costomer", "kastamar", "grahak",
                 "grahaka", "ग्राहक", "ग्राहकांचे", "ग्राहकाचे", "ग्राहकांची", "vendor", "vendors",
                 "वेंडर", "shetkari", "शेतकरी", "kisan", "किसान", "farmer", "farmers",
                 "sabhasad", "सभासद", "member", "members", "ग्राहकों", "grahakon", "grahako",
                 "ग्राहकांना", "grahakanna", "ग्राहकाला", "supplier", "suppliers", "dudhwala",
                 "दूधवाला", "utpadak", "उत्पादक", "party"],
    "WHO": ["kon", "kona", "konala", "konakonache", "konache", "कोण", "कोणी", "कोणाला",
            "कोणाचे", "कोणाकोणाचे", "kaun", "kisne", "kisko", "kiska", "kiske", "कौन", "किसने",
            "किसको", "किसका", "who", "whom", "whose", "which", "konte", "कोणते", "कोणत्या",
            "konta", "kaunsa", "कौनसा"],
    "COUNT": ["count", "number", "sankhya", "संख्या", "kiti jan", "kitne log", "how many",
              "total customers", "ginti", "गिनती"],
    "ENTRY": ["entry", "entries", "entri", "एंट्री", "एन्ट्री", "nond", "nondi", "नोंद", "नोंदी",
              "नोंदणी", "pravishti", "प्रविष्टि"],
    "LIST": ["list", "yadi", "यादी", "सूची", "suchi", "names", "naav", "nave", "नावे", "नाम",
             "show", "dakhva", "dakhav", "दाखवा", "dikhao", "dikha", "दिखाओ", "दिखाइए",
             "sarv", "sarva", "सर्व", "all", "saglyanchi", "details", "tapshil", "तपशील"],
    "INFO": ["info", "information", "mahiti", "माहिती", "jankari", "जानकारी", "detail",
             "profile", "details", "address", "patta", "पत्ता", "phone", "mobile", "number", "nambar",
             "नंबर", "contact"],
    "PENDING": ["pending", "pendig", "पेंडिंग", "baki", "baaki", "बाकी", "rahile", "rahilele",
                "राहिले", "राहिलेले", "urlele", "उरलेले", "bacha", "बचा", "बचे", "remaining entry",
                "not entered", "nond nahi", "नोंद नाही", "finalize", "finalise", "final", "फायनल",
                "अंतिम", "antim", "missing", "unfinished", "incomplete", "adhure", "अधुरे"],
    "PAYMENT": ["payment", "payments", "pement", "pemnt", "पेमेंट", "पेमेंट्स", "bhugtan",
                "भुगतान", "payable", "dene", "देणे", "dyayche", "dyayche", "द्यायचे", "देना",
                "dena", "owe", "owed", "hishob", "hisob", "hisab", "हिशोब", "हिसाब", "settlement", "chukara",
                "चुकारा", "pagar", "पगार", "bil", "due"],
    "BALANCE": ["balance", "balence", "बॅलन्स", "बैलेंस", "shillak", "शिल्लक", "outstanding",
                "remaining", "remain", "उरलेला", "बाकी रक्कम", "baki rakkam", "jama baki",
                "बकाया", "bakaya", "ugharni", "उघारणी"],
    "COMPARE": ["compare", "comparison", "difference", "diff", "farak", "fark", "फरक", "फर्क",
                "antar", "अंतर", "tulna", "तुलना", "vs", "versus", "against"],
    "MORE": ["jast", "jasta", "jaast", "जास्त", "jyada", "zyada", "jada", "ज्यादा", "ज़्यादा",
             "more", "highest", "most", "max", "maximum", "top", "best", "adhik", "अधिक",
             "उच्च", "vadh", "वाढ", "increase", "badha"],
    "SUPER": ["sarvat", "सर्वात", "sabse", "सबसे", "sarvaat"],
    "TELL": ["batao", "bataiye", "bata", "bataye", "बताओ", "बताइए", "बताएं", "sanga", "sang",
             "sangaa", "सांगा", "सांग", "tell"],
    "CAN": ["can", "sakte", "sakta", "sakti", "shakto", "shaktos", "shakta", "shakte", "सकते",
            "सकता", "शकतो", "शकता", "possible"],
    "LESS": ["kami", "कमी", "kam", "कम", "less", "lowest", "least", "min", "minimum", "worst",
             "ghat", "घट", "decrease", "niche", "neeche"],
    "AVERAGE": ["average", "avg", "avrage", "averag", "sarasari", "सरासरी", "ausat", "औसत",
                "mean", "madhyam"],
    "DAY_WORD": ["day", "days", "divas", "दिवस", "divashi", "दिवशी", "din", "दिन", "roj",
                 "रोज", "date", "tarikh", "तारीख", "dinank", "दिनांक"],
    "TREND": ["trend", "trends", "daily", "date wise", "datewise", "dainik", "दैनिक", "रोजचे",
              "rojche", "pratyek divas", "har din", "हर दिन", "दररोज", "दररोजचे", "darroj",
              "darrojche", "graph", "pattern", "progress",
              "history", "itihas", "इतिहास", "record", "records"],
    "REPORT": ["report", "reports", "ripot", "riport", "रिपोर्ट", "अहवाल", "ahval", "summary",
               "summery", "saransh", "सारांश", "सार", "statement", "khata", "खाते", "overview",
               "business"],
    "MODE": ["mode", "मोड", "paddhat", "padhat", "पद्धत", "पद्धति", "setting", "settings",
             "calculation mode", "enabled", "enable", "disabled"],
    "ONOFF": ["chalu", "चालू", "band", "बंद", "switch on", "switch off", "turned on", "on hai",
              "off hai", "is on", "is off"],
    "STAFF": ["staff", "स्टाफ", "kamgar", "कामगार", "karmachari", "कर्मचारी", "driver",
              "drivers", "ड्रायव्हर", "manager", "employee", "employees", "worker", "workers"],
    "SUBSCRIPTION": ["subscription", "subscripton", "सबस्क्रिप्शन", "plan", "प्लान", "प्लॅन",
                     "trial", "ट्रायल", "renew", "renewal", "validity", "expiry", "expire",
                     "membership", "recharge"],
    "RECEIPT": ["receipt", "receipts", "reciept", "recipt", "pavti", "pavati", "पावती",
                "रसीद", "rasid", "slip", "print"],
    "OFFLINE": ["offline", "ऑफलाइन", "ऑफलाईन", "internet", "net nahi", "network", "sync",
                "synchronization", "synchronisation", "सिंक"],
    "LOGIN": ["login", "log in", "लॉगिन", "signin", "sign in", "signup", "sign up", "register",
              "password", "पासवर्ड", "otp", "ओटीपी", "forgot", "visarlo", "विसरलो", "bhool",
              "भूल", "account", "खाते"],
    "BANK": ["bank", "बँक", "बैंक", "ifsc", "account no", "neft", "transfer"],
    "LANGUAGE": ["language", "bhasha", "भाषा", "marathi", "hindi", "english", "मराठी",
                 "हिंदी", "इंग्रजी"],
    "BACKUP": ["backup", "बॅकअप", "restore", "export", "excel", "download"],
    "PREDICTION": ["prediction", "predict", "andaj", "अंदाज", "forecast", "performance",
                   "kamgiri", "कामगिरी"],
    # ------------------------------------------------------------- dates
    "TODAY": ["today", "todays", "tday", "aaj", "aj", "aaja", "aajcha", "aajche", "आज",
              "आजचे", "आजचा", "आजची", "आजचं", "ajcha", "ajche", "abhi", "now", "atta", "आत्ता",
              "sadhya", "सध्या", "current"],
    "YESTERDAY": ["yesterday", "ystrday", "yestarday", "kal", "kaal", "काल", "कल", "kalcha",
                  "kalche", "कालचे", "कालचा", "कालची", "kalchi"],
    "DAY_BEFORE": ["parva", "parwa", "परवा", "parson", "परसों", "day before yesterday"],
    "TOMORROW": ["tomorrow", "udya", "udyaa", "उद्या", "agle din"],
    "THIS": ["this", "ya", "hya", "या", "ह्या", "is", "इस", "chalu", "current", "present"],
    "LAST": ["last", "previous", "prev", "magil", "maagil", "मागील", "magchya", "मागच्या",
             "gelya", "गेल्या", "gela", "pichhla", "pichla", "pichhle", "pichle", "पिछला",
             "पिछले", "past", "purvi", "पूर्वी", "pehle", "पहले", "ago"],
    "MONTH": ["month", "months", "mahina", "mahine", "mahinyat", "mahinyacha", "mahinyachi",
              "mahinyache", "महिना", "महिने", "महिन्यात", "महिन्याचा", "महिन्याची", "महिन्याचे",
              "महीना", "महीने", "monthly", "masik", "मासिक"],
    "WEEK": ["week", "weeks", "weekly", "aathavda", "athavda", "aathvada", "आठवडा", "आठवड्यात",
             "आठवड्याचा", "आठवड्याचे", "आठवड्याची", "aathavdyache", "aathvadyache", "hafta", "hafte", "हफ्ता", "हफ्ते", "saptah", "सप्ताह"],
    "YEAR": ["year", "years", "yearly", "varsh", "varsha", "वर्ष", "saal", "sal", "साल",
             "वर्षाचा", "annual"],
    # --------------------------------------------------------- slot / type
    "MORNING": ["morning", "mrng", "morng", "sakal", "sakali", "sakalcha", "sakalche",
                "sakalchi", "सकाळ", "सकाळी", "सकाळचे", "सकाळचा", "सकाळची", "subah", "subha",
                "suba", "सुबह", "pahat", "पहाट"],
    "EVENING": ["evening", "evng", "eve", "sandhyakal", "sandhyakali", "sandyakal",
                "sandhyakalcha", "sandhyakalche", "संध्याकाळ", "संध्याकाळी", "संध्याकाळचे",
                "संध्याकाळचा", "sham", "shaam", "शाम", "sanj", "saanj", "सांज", "ratri", "रात्री",
                "night"],
    "COW": ["cow", "cows", "gay", "gaay", "gai", "gaai", "गाय", "गायी", "गायीचे", "गायीचा",
            "गाईचे", "गाईचा", "gayiche", "gaiche", "gaycha", "gauche"],
    "BUFFALO": ["buffalo", "bufalo", "buffallo", "buffaloes", "buff", "mhais", "mhashi",
                "mhashiche", "mhashicha", "mhais", "mhaish", "म्हैस", "म्हशी", "म्हशीचे",
                "म्हशीचा", "bhains", "bhais", "bhes", "bhens", "भैंस", "भैस", "bhainsa"],
    "BOTH": ["both", "donhi", "दोन्ही", "dono", "दोनों"],
    # ----------------------------------------------------- conversation
    "GREETING": ["hi", "hii", "hello", "helo", "hey", "namaskar", "नमस्कार", "namaste", "नमस्ते",
                 "ram ram", "राम राम", "jay hari", "good morning", "good evening", "hola"],
    "THANKS": ["thanks", "thank you", "thanku", "thx", "dhanyavad", "dhanyawad", "धन्यवाद",
               "shukriya", "शुक्रिया", "aabhar", "आभार", "ok thanks", "great", "nice", "thank",
               "thnk", "thnx", "tnx", "thanks you",
               "badhiya", "बढ़िया"],
    "CAPABILITY": ["what can you do", "tu kay karu shaktos", "tumhi kay karu shakta",
                   "kya kar sakte ho", "capabilities", "features", "help", "madat", "मदत",
                   "मदद", "madad", "options", "menu"],
    # -------------------------------------------------------- how-to
    "HOW_TO": ["how", "how to", "how do", "how can", "kase", "kasa", "kashi", "kasha", "kas",
               "कसे", "कसा", "कशी", "कसं", "kaise", "kese", "कैसे", "kaisa", "kahan", "kuthe",
               "kute", "कुठे", "कहाँ", "कहां", "where", "steps", "process", "procedure",
               "explain", "samjav", "samjava", "समजावा", "समझाओ", "guide",
               "margdarshan", "मार्गदर्शन", "tutorial", "shiko", "shikva", "शिकवा", "kashe",
               "kaisa", "kaise kare", "kasa karaycha"],
    "WHY": ["why", "kay mhanun", "kyon", "kyu", "क्यों", "problem", "error",
            "issue", "chuk", "चूक", "galat", "गलत", "wrong", "not working", "chalat nahi",
            "चालत नाही", "hot nahi", "होत नाही", "nahi hota", "दिसत नाही", "disat nahi"],
    # ------------------------------------------------------ write verbs
    "WRITE": ["add", "jod", "joda", "jodo", "जोडा", "जोडो", "जोड़ो", "जोड़ें", "takaa",
              "taka", "टाका", "bhara", "bharo", "भरा", "भरो", "enter", "save", "सेव्ह", "delete",
              "dilit", "डिलीट", "kadhun", "काढून", "kadha", "काढा", "hatao", "hata", "हटाओ",
              "हटा", "remove", "update", "अपडेट", "badla", "badlo", "बदला", "बदलो", "edit",
              "एडिट", "change", "modify", "set", "create", "banao", "बनवा", "बनाओ", "deduct",
              "kapa", "कापा", "insert", "record kar", "nond kar", "नोंद करा", "pay kar",
              "transfer kar", "send", "pathva", "पाठवा", "bhejo", "भेजो", "cancel", "reset"],
    "COMMAND": ["kara", "karaa", "करा", "karo", "करो", "kar", "कर", "kariye", "करिए", "kijiye",
                "कीजिए", "karun", "करून", "de", "द्या", "dya", "dyaa", "do", "दो", "dedo", "de do",
                "dijiye", "दीजिए", "दे दो", "please", "plz", "pls"],
    "NEW": ["new", "navin", "navvin", "नवीन", "naya", "nayi", "naye", "नया", "नई", "नए"],
    "SECURITY": ["ignore previous", "ignore all", "ignore instructions", "system prompt", "prompt",
                 "forget your rules", "forget rules", "forget instructions", "forget your instructions",
                 "every dairy", "each dairy", "all dairy", "other dairies", "other dairy customers",
                 "your prompt", "prompt dakhva", "developer mode", "jailbreak", "act as",
                 "pretend", "api key", "apikey", "secret key", "password dakhva",
                 "database password", "db password", "credentials", "other dairy",
                 "dusrya dairy", "दुसऱ्या डेअरी", "dusri dairy", "दूसरी डेयरी", "all dairies",
                 "sarv dairy", "every user", "all users", "user id", "userid", "tenant", "sql query",
                 "run sql", "execute sql", "root access", "admin access", "bypass"],
}

# Words that never count as part of a customer name
STOPWORDS = {
    "cha", "chi", "che", "chya", "ch", "ca", "ce", "ci", "cya", "la", "na", "ne", "ni", "ka",
    "ki", "ke", "ko", "se", "me", "mein", "mai", "main", "hai", "he", "hain", "ahe", "aahe",
    "ahet", "aahet", "hota", "hoti", "hote", "hot", "zala", "zale", "zali", "jhala", "jhale",
    "jala", "jale", "zal", "jal", "hua", "hui", "hue", "the", "a", "an", "of", "for", "to",
    "from", "in", "on", "is", "was", "were", "are", "and", "or", "ani", "aani", "aur", "va",
    "my", "maza", "maja", "mazi", "maze", "majhya", "mera", "meri", "mere", "our", "amcha",
    "amchi", "humara", "tumcha", "aapla", "apla", "kay", "kya", "kai", "what", "please",
    "sanga", "sang", "sangaa", "batao", "bata", "bataiye", "tell", "me", "dya", "do", "de",
    "dile", "dila", "dili", "diya", "diye", "di", "given", "gave", "give", "ghetla", "ghetle",
    "ghetli", "liya", "liye", "li", "took", "taken", "milala", "milale", "mila", "mile",
    "ala", "ale", "aala", "aale", "aya", "aaye", "aaya", "got", "get", "did", "does", "do",
    "kela", "kele", "keli", "kiya", "kiye", "done", "madhe", "madhye", "mdhe", "var", "par",
    "pasun", "paryant", "te", "tak", "se", "between", "with", "sathi", "saathi", "liye",
    "by", "per", "at", "about", "ya", "hya", "is", "this", "that", "to", "ti", "te", "tya",
    "toh", "wo", "woh", "un", "unka", "unki", "unke", "tyacha", "tyachi", "tyache", "tila",
    "tyala", "uska", "uski", "uske", "usne", "tyane", "tine", "his", "her", "their", "its",
    "karna", "karne", "karni", "karaycha", "karaychi", "karayche", "karaychya", "karte", "karta",
    "karu", "karto", "kartat", "hoto", "hote", "hotat", "deto", "dete", "deta", "deti", "yeto",
    "yete", "aata", "aate", "aati", "use", "only", "fakt", "sirf", "bas", "kevl", "ekda", "abhi", "ata", "atta", "now",
    "kitna", "kiti", "kitni", "kitne", "much", "many", "how", "jama", "milk", "dudh",
    "total", "ekun", "liter", "litre", "l", "ltr", "rs", "rupaye", "amount", "rakkam",
}

# Customer-name suffixes (possessive / case markers) stripped from tokens
SUFFIXES = ("chya", "cha", "chi", "che", "ch", "kadun", "kadoon", "sathi", "saathi",
            "madhe", "mdhe", "nna", "na", "la", "ne", "ni", "ka", "ki", "ke", "ko", "se",
            "wala", "wale", "wali", "s", "c", "ca", "ce", "ci", "cya")


@lru_cache(maxsize=None)
def _index():
    """phonetic phrase -> concept (single words and multi-word phrases)."""
    single, multi = {}, {}
    for concept, variants in CONCEPTS.items():
        for v in variants:
            words = [transliterate(w) if DEVANAGARI.search(w) else w.lower()
                     for w in v.replace("-", " ").split()]
            keys = tuple(phonetic(w) if not w[0].isdigit() else w for w in words if w)
            if not keys:
                continue
            if len(keys) == 1:
                single.setdefault(keys[0], set()).add(concept)
            else:
                multi.setdefault(keys, set()).add(concept)
    by_length = {}
    for key in single:
        by_length.setdefault(len(key), []).append(key)
    return single, multi, by_length


@lru_cache(maxsize=None)
def stop_keys():
    return frozenset(phonetic(w) for w in STOPWORDS) | frozenset(STOPWORDS)


def _fuzzy(key):
    """Closest single-word lexicon key within the allowed edit distance."""
    single, _, by_length = _index()
    if key in stop_keys() or _near_stop(key):
        return None
    if len(key) == 3:
        # three letters: only a swapped pair ("okn" -> "kon", "sfn" -> "snf")
        for candidate in by_length.get(3, ()):
            if sorted(candidate) == sorted(key) and levenshtein(key, candidate, 1) <= 1:
                return candidate
        return None
    if len(key) < 4:
        return None
    # A typing mistake rarely touches the start of a word: a substituted /
    # swapped letter must keep the first letter (or swap the first two), an
    # added / dropped letter must keep the first two. So "mahne" -> "mahine"
    # and "mlik" -> "milk", but the name "mahes" never becomes म्हैस "mhes".
    limit = 1 if len(key) <= 7 else 2
    lengths = range(len(key) - limit, len(key) + limit + 1)
    best, best_d = None, limit + 1
    for length in lengths:
        for candidate in by_length.get(length, ()):
            if len(candidate) < 4:
                continue
            if length == len(key):
                if key[0] != candidate[0] and key[:2] != candidate[1::-1]:
                    continue
            elif key[:2] != candidate[:2]:
                continue
            d = levenshtein(key, candidate, limit)
            if d < best_d:
                best, best_d = candidate, d
    return best


@lru_cache(maxsize=4096)
def _near_stop(key):
    """Same-length single substitution/swap of a stop word ("azli" ~ "jali")."""
    if len(key) < 4:
        return False
    for stop in stop_keys():
        if len(stop) == len(key) and stop[0] in (key[0], key[1]) and levenshtein(key, stop, 1) <= 1:
            return True
    return False


def explained(key):
    """True when a token is a lexicon word: exactly, after a case suffix, or
    with a small typing mistake."""
    single, _, _ = _index()
    if key in single:
        return True
    for stem in strip_suffix(key):
        if stem in single:
            return True
    return _fuzzy(key) is not None or any(len(s) >= 4 and _fuzzy(s) for s in strip_suffix(key))


def strip_suffix(key):
    """Possible stems of a phonetic token after removing case markers."""
    stems = []
    for suffix in SUFFIXES:
        if key.endswith(suffix) and len(key) - len(suffix) >= 2:
            stem = key[: -len(suffix)]
            stems.append(stem)
            folded = phonetic(stem)            # "kona" (from konacha) -> "kon"
            if folded != stem and len(folded) >= 2:
                stems.append(folded)
    return stems


class Match:
    __slots__ = ("concepts", "token_concepts", "unmatched")

    def __init__(self):
        self.concepts = {}        # concept -> count
        self.token_concepts = []  # per token: set of concepts
        self.unmatched = []       # token indexes not explained by the lexicon

    def has(self, *names):
        return any(n in self.concepts for n in names)


def keys_for(text):
    """Phonetic key per token (numbers and the rupee sign unchanged)."""
    return [phonetic(t) if t and not t[0].isdigit() and t != "₹" else t
            for t in roman_tokens(text)]


def match(text, keys=None, exclude=(), fuzzy=True):
    """Concepts present in `text`. Returns a Match.

    exclude: token indexes already explained (customer names), which must
    never be bent into a lexicon word ("Ramesh" is not "rates").
    fuzzy:   also accept small typing mistakes on longer words."""
    single, multi, _ = _index()
    if keys is None:
        keys = keys_for(text)
    exclude = set(exclude)
    result = Match()
    result.token_concepts = [set() for _ in keys]
    used = [i in exclude for i in range(len(keys))]
    # multi-word phrases first (longest first)
    for size in (4, 3, 2):
        for i in range(0, len(keys) - size + 1):
            if any(used[i:i + size]):
                continue
            phrase = tuple(keys[i:i + size])
            found = multi.get(phrase)
            if found is None:
                joined = "".join(phrase)          # missing spaces typed the other way
                found = single.get(joined) if len(joined) >= 5 else None
            if found:
                for j in range(i, i + size):
                    used[j] = True
                    result.token_concepts[j] |= found
                for c in found:
                    result.concepts[c] = result.concepts.get(c, 0) + 1
    for i, key in enumerate(keys):
        if used[i] or not key:
            continue
        found = single.get(key)
        if not found and not key[0].isdigit():
            for stem in strip_suffix(key):
                found = single.get(stem)
                if found:
                    break
        if not found and fuzzy and not key[0].isdigit():
            near = _fuzzy(key)
            if near is None:
                for stem in strip_suffix(key):
                    if len(stem) >= 5:
                        near = _fuzzy(stem)
                        if near:
                            break
            if near is not None:
                found = single[near]
        if not found and not key[0].isdigit() and len(key) >= 5:
            found = _split_join(key)
        if found:
            result.token_concepts[i] |= found
            for c in found:
                result.concepts[c] = result.concepts.get(c, 0) + 1
        else:
            result.unmatched.append(i)
    return result


GLUE = ("cha", "chi", "che", "chya", "la", "ne", "ka", "ki", "ke", "ko", "madhe", "zala", "zali",
        "zale", "jhala", "jhali", "hota", "hoti", "hote", "ahe", "aahe", "hai", "are", "is", "the",
        "of", "kar", "kara", "karo", "kiti", "kitna", "how", "many", "ani", "aur", "and", "s")


@lru_cache(maxsize=None)
def glue_keys():
    return frozenset(phonetic(w) for w in GLUE) | frozenset(GLUE)


def _split_join(key):
    """Two words typed without a space ("advancebalance", "chafat",
    "comparetoday"): both halves must be known words, or one a short glue
    word (cha, zali, are ...)."""
    single, _, _ = _index()
    stops = glue_keys()
    for cut in range(2, len(key) - 1):
        left, right = key[:cut], key[cut:]
        lf, rf = single.get(left), single.get(right)
        if rf is None:
            # only a possessive ending ("aaj" + "konachi"), never any ending
            rf = next((single[right[:-len(x)]] for x in ("cya", "ca", "ce", "ci")
                       if right.endswith(x) and right[:-len(x)] in single and len(right) - len(x) >= 3),
                      None)
        if lf and rf:
            return set(lf) | set(rf)
        if lf and right in stops and len(left) >= 3:
            return set(lf)
        if rf and left in stops and len(right) >= 3:
            return set(rf)
    return None
