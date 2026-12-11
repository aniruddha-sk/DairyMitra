"""
Reply texts in five forms: English, Marathi, Hindi, Roman Marathi
("mr-Latn") and Roman Hindi / Hinglish ("hi-Latn").

Templates only ever receive values returned by the data tools; nothing in
this module invents a number. Placeholders use str.format.
"""
from datetime import date
from decimal import Decimal

LANGS = ("en", "mr", "hi", "mr-Latn", "hi-Latn")


def base_lang(lang):
    return {"mr-Latn": "mr", "hi-Latn": "hi"}.get(lang, lang)


# ---------------------------------------------------------------- formatting
def _group_indian(int_part):
    s = str(int_part)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts) + "," + tail


def num(value):
    """12.50 -> '12.5', 250.00 -> '250', 12345.6 -> '12,345.6'."""
    if value is None:
        return "-"
    d = Decimal(str(value)).quantize(Decimal("0.01"))
    sign = "-" if d < 0 else ""
    d = abs(d)
    int_part = int(d)
    frac = str(d).split(".")[1] if "." in str(d) else "00"
    frac = frac.rstrip("0")
    return sign + _group_indian(int_part) + ("." + frac if frac else "")


def litres(value, lang="en"):
    return f"{num(value)} L"


def rupees(value):
    if value is None:
        return "-"
    d = Decimal(str(value)).quantize(Decimal("0.01"))
    int_part = int(abs(d))
    frac = f"{abs(d):.2f}".split(".")[1]
    text = "₹" + _group_indian(int_part) + ("" if frac == "00" else "." + frac)
    return ("-" if d < 0 else "") + text


def dmy(d):
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return d.strftime("%d/%m/%Y") if d else "-"


WORDS = {
    "morning": {"en": "morning", "mr": "सकाळ", "hi": "सुबह", "mr-Latn": "sakal", "hi-Latn": "subah"},
    "evening": {"en": "evening", "mr": "संध्याकाळ", "hi": "शाम", "mr-Latn": "sandhyakal", "hi-Latn": "shaam"},
    "cow": {"en": "cow", "mr": "गाय", "hi": "गाय", "mr-Latn": "gay", "hi-Latn": "gaay"},
    "buffalo": {"en": "buffalo", "mr": "म्हैस", "hi": "भैंस", "mr-Latn": "mhais", "hi-Latn": "bhains"},
    "both": {"en": "cow & buffalo", "mr": "गाय व म्हैस", "hi": "गाय और भैंस", "mr-Latn": "gay va mhais",
             "hi-Latn": "gaay aur bhains"},
    "advance": {"en": "advance", "mr": "ॲडव्हान्स", "hi": "एडवांस", "mr-Latn": "advance", "hi-Latn": "advance"},
    "deduction": {"en": "deduction", "mr": "कपात", "hi": "कटौती", "mr-Latn": "kapat", "hi-Latn": "katauti"},
    "milk": {"en": "milk", "mr": "दूध", "hi": "दूध", "mr-Latn": "dudh", "hi-Latn": "doodh"},
    "today": {"en": "today", "mr": "आज", "hi": "आज", "mr-Latn": "aaj", "hi-Latn": "aaj"},
    "yesterday": {"en": "yesterday", "mr": "काल", "hi": "कल", "mr-Latn": "kal", "hi-Latn": "kal"},
    "day_before": {"en": "the day before yesterday", "mr": "परवा", "hi": "परसों", "mr-Latn": "parva",
                   "hi-Latn": "parson"},
    "saved": {"en": "not final", "mr": "अंतिम नाही", "hi": "अंतिम नहीं", "mr-Latn": "final nahi",
              "hi-Latn": "final nahi"},
    "final": {"en": "final", "mr": "अंतिम", "hi": "अंतिम", "mr-Latn": "final", "hi-Latn": "final"},
}


def word(key, lang):
    return WORDS.get(key, {}).get(lang) or WORDS.get(key, {}).get(base_lang(lang)) or key


def period(spec, lang):
    """Human label for a DateSpec (or a (start, end) pair)."""
    if isinstance(spec, tuple):
        start, end, kind = spec[0], spec[1], "date" if spec[0] == spec[1] else "range"
    else:
        start, end, kind = spec.start, spec.end, spec.kind
    if kind in ("today", "yesterday", "day_before"):
        return word(kind, lang)
    if start == end:
        return {"en": f"on {dmy(start)}", "mr": f"{dmy(start)} रोजी", "hi": f"{dmy(start)} को",
                "mr-Latn": f"{dmy(start)} roji", "hi-Latn": f"{dmy(start)} ko"}[lang]
    rng = {"en": f"{dmy(start)} to {dmy(end)}", "mr": f"{dmy(start)} ते {dmy(end)}",
           "hi": f"{dmy(start)} से {dmy(end)}", "mr-Latn": f"{dmy(start)} te {dmy(end)}",
           "hi-Latn": f"{dmy(start)} se {dmy(end)}"}[lang]
    names = {
        "this_month": {"en": "this month", "mr": "या महिन्यात", "hi": "इस महीने", "mr-Latn": "ya mahinyat",
                       "hi-Latn": "is mahine"},
        "last_month": {"en": "last month", "mr": "मागील महिन्यात", "hi": "पिछले महीने",
                       "mr-Latn": "magil mahinyat", "hi-Latn": "pichhle mahine"},
        "this_week": {"en": "this week", "mr": "या आठवड्यात", "hi": "इस हफ्ते", "mr-Latn": "ya aathavdyat",
                      "hi-Latn": "is hafte"},
        "last_week": {"en": "last week", "mr": "मागील आठवड्यात", "hi": "पिछले हफ्ते",
                      "mr-Latn": "magil aathavdyat", "hi-Latn": "pichhle hafte"},
        "this_year": {"en": "this year", "mr": "या वर्षी", "hi": "इस साल", "mr-Latn": "ya varshi",
                      "hi-Latn": "is saal"},
        "last_year": {"en": "last year", "mr": "मागील वर्षी", "hi": "पिछले साल", "mr-Latn": "magil varshi",
                      "hi-Latn": "pichhle saal"},
    }
    if kind in names:
        return f"{names[kind][lang]} ({rng})"
    return rng


# ------------------------------------------------------------------ messages
M = {
    "no_data": {
        "en": "I could not find any matching records in your DairyPro data ({period}).",
        "mr": "तुमच्या DairyPro नोंदींमध्ये ({period}) जुळणारी कोणतीही नोंद नाही.",
        "hi": "आपके DairyPro रिकॉर्ड में ({period}) कोई मेल खाता रिकॉर्ड नहीं है।",
        "mr-Latn": "Tumchya DairyPro nondinmadhe ({period}) julnari konatihi nond nahi.",
        "hi-Latn": "Aapke DairyPro records mein ({period}) koi matching record nahi hai.",
    },
    "milk_none": {
        "en": "No milk has been recorded {period}{filter} yet.",
        "mr": "{period}{filter} अजून दुधाची कोणतीही नोंद झालेली नाही.",
        "hi": "{period}{filter} अभी तक दूध की कोई एंट्री नहीं हुई है।",
        "mr-Latn": "{period}{filter} ajun dudhachi konatihi nond zaleli nahi.",
        "hi-Latn": "{period}{filter} abhi tak doodh ki koi entry nahi hui hai.",
    },
    "last_collection": {
        "en": "The last collection was on {date}: {total} ({entries} entries).",
        "mr": "शेवटची नोंद {date} रोजी: {total} ({entries} नोंदी).",
        "hi": "आखिरी एंट्री {date} को: {total} ({entries} एंट्री)।",
        "mr-Latn": "Shevatchi nond {date} roji: {total} ({entries} nondi).",
        "hi-Latn": "Aakhri entry {date} ko: {total} ({entries} entries).",
    },
    "no_collection_ever": {
        "en": "There are no milk entries in this dairy yet.",
        "mr": "या डेअरीत अजून दुधाची एकही नोंद नाही.",
        "hi": "इस डेयरी में अभी तक दूध की कोई एंट्री नहीं है।",
        "mr-Latn": "Ya dairyt ajun dudhachi ekhi nond nahi.",
        "hi-Latn": "Is dairy mein abhi tak doodh ki koi entry nahi hai.",
    },
    "which_period": {
        "en": "For which period? Choose one or type it (e.g. \u201cthis month\u201d, \u201c1 to 15 Nov\u201d).",
        "mr": "कोणत्या कालावधीचा? निवडा किंवा लिहा (उदा. \u201cया महिन्याचा\u201d, \u201c1 ते 15 नोव्हेंबर\u201d).",
        "hi": "किस अवधि का? चुनें या लिखें (जैसे \u201cइस महीने का\u201d, \u201c1 से 15 नवंबर\u201d)।",
        "mr-Latn": "Konatya kalavadhicha? Nivda kiva liha (uda. \u201cya mahinyacha\u201d, \u201c1 te 15 nov\u201d).",
        "hi-Latn": "Kis period ka? Chunein ya likhein (jaise \u201cis mahine ka\u201d, \u201c1 se 15 nov\u201d).",
    },
    "confirm_intent": {
        "en": "Do you want: {title}{who}?", "mr": "तुम्हाला हे हवे आहे का: {title}{who}?",
        "hi": "क्या आपको यह चाहिए: {title}{who}?", "mr-Latn": "Tumhala he have ahe ka: {title}{who}?",
        "hi-Latn": "Kya aapko yeh chahiye: {title}{who}?",
    },
    "yes_show": {"en": "Yes, show it", "mr": "हो, दाखवा", "hi": "हाँ, दिखाइए", "mr-Latn": "Ho, dakhva",
                 "hi-Latn": "Haan, dikhaiye"},
    "milk_total": {
        "en": "Milk collected {period}: {total} ({entries} entries, {customers} customers).",
        "mr": "{period} एकूण {total} दूध जमा झाले ({entries} नोंदी, {customers} ग्राहक).",
        "hi": "{period} कुल {total} दूध जमा हुआ ({entries} एंट्री, {customers} ग्राहक)।",
        "mr-Latn": "{period} ekun {total} dudh jama zala ({entries} nondi, {customers} grahak).",
        "hi-Latn": "{period} total {total} doodh jama hua ({entries} entries, {customers} customers).",
    },
    "milk_filtered": {
        "en": "{period}, {filter} milk: {total} ({entries} entries, {customers} customers).",
        "mr": "{period} {filter} दूध: {total} ({entries} नोंदी, {customers} ग्राहक).",
        "hi": "{period} {filter} दूध: {total} ({entries} एंट्री, {customers} ग्राहक)।",
        "mr-Latn": "{period} {filter} dudh: {total} ({entries} nondi, {customers} grahak).",
        "hi-Latn": "{period} {filter} doodh: {total} ({entries} entries, {customers} customers).",
    },
    "slot_line": {
        "en": "{slot}: {total} (cow {cow}, buffalo {buffalo})",
        "mr": "{slot}: {total} (गाय {cow}, म्हैस {buffalo})",
        "hi": "{slot}: {total} (गाय {cow}, भैंस {buffalo})",
        "mr-Latn": "{slot}: {total} (gay {cow}, mhais {buffalo})",
        "hi-Latn": "{slot}: {total} (gaay {cow}, bhains {buffalo})",
    },
    "amount_line": {
        "en": "Milk amount: {amount}", "mr": "दुधाची रक्कम: {amount}", "hi": "दूध की रकम: {amount}",
        "mr-Latn": "Dudhachi rakkam: {amount}", "hi-Latn": "Doodh ki rakam: {amount}",
    },
    "amount_staff": {
        "en": "(Amounts are visible to the dairy owner only.)",
        "mr": "(रक्कम फक्त डेअरी मालकाला दिसते.)",
        "hi": "(रकम केवल डेयरी मालिक को दिखती है।)",
        "mr-Latn": "(Rakkam fakt dairy malkala diste.)",
        "hi-Latn": "(Rakam sirf dairy owner ko dikhti hai.)",
    },
    "amount_too_large": {
        "en": "The amount for such a long period is shown on the Calculation page.",
        "mr": "इतक्या मोठ्या कालावधीची रक्कम 'हिशोब' पानावर पहा.",
        "hi": "इतनी लंबी अवधि की रकम 'हिशोब' पेज पर देखें।",
        "mr-Latn": "Itkya motha kalavadhichi rakkam 'Hishob' panavar paha.",
        "hi-Latn": "Itni lambi avadhi ki rakam 'Hishob' page par dekhein.",
    },
    "rate_missing": {
        "en": "Note: {n} litre-rate entries have no milk rate for their date, so they are counted at ₹0. Check Milk Rate.",
        "mr": "टीप: {n} नोंदींसाठी त्या तारखेचा दूध दर नाही, त्यामुळे त्या ₹0 ने मोजल्या. 'दूध दर' तपासा.",
        "hi": "नोट: {n} एंट्री के लिए उस तारीख का दूध दर नहीं है, इसलिए वे ₹0 पर गिनी गईं। 'दूध दर' देखें।",
        "mr-Latn": "Tip: {n} nondinsathi tya tarkhecha dudh dar nahi, mhanun tya ₹0 ne mojlya. 'Dudh dar' tapasa.",
        "hi-Latn": "Note: {n} entries ke liye us date ka rate nahi hai, isliye ₹0 par gini gayi. 'Dudh dar' dekhein.",
    },
    "milk_average": {
        "en": "{period}: average {avg} per collection day ({days} days with milk, total {total}).",
        "mr": "{period}: दररोज सरासरी {avg} ({days} दिवस दूध आले, एकूण {total}).",
        "hi": "{period}: रोज़ औसत {avg} ({days} दिन दूध आया, कुल {total})।",
        "mr-Latn": "{period}: roj sarasari {avg} ({days} divas dudh aale, ekun {total}).",
        "hi-Latn": "{period}: roz average {avg} ({days} din doodh aaya, total {total}).",
    },
    "milk_max_day": {
        "en": "{who}{period}: the highest collection was {litres} on {date}.",
        "mr": "{who}{period}: सर्वात जास्त दूध {date} रोजी {litres} आले.",
        "hi": "{who}{period}: सबसे ज़्यादा दूध {date} को {litres} आया।",
        "mr-Latn": "{who}{period}: sarvat jast dudh {date} roji {litres} aale.",
        "hi-Latn": "{who}{period}: sabse zyada doodh {date} ko {litres} aaya.",
    },
    "milk_min_day": {
        "en": "{who}{period}: the lowest collection was {litres} on {date} (days with an entry only).",
        "mr": "{who}{period}: सर्वात कमी दूध {date} रोजी {litres} आले (नोंद असलेले दिवस).",
        "hi": "{who}{period}: सबसे कम दूध {date} को {litres} आया (एंट्री वाले दिन)।",
        "mr-Latn": "{who}{period}: sarvat kami dudh {date} roji {litres} aale (nond aslele divas).",
        "hi-Latn": "{who}{period}: sabse kam doodh {date} ko {litres} aaya (entry wale din).",
    },
    "milk_entries": {
        "en": "{period}: {entries} milk entries saved for {customers} customers ({total}).",
        "mr": "{period}: {customers} ग्राहकांच्या {entries} दूध नोंदी झाल्या ({total}).",
        "hi": "{period}: {customers} ग्राहकों की {entries} दूध एंट्री हुईं ({total})।",
        "mr-Latn": "{period}: {customers} grahakanchya {entries} dudh nondi zalya ({total}).",
        "hi-Latn": "{period}: {customers} customers ki {entries} milk entries huin ({total}).",
    },
    "customer_milk": {
        "en": "{name} — {period}: {total} milk.",
        "mr": "{name} — {period}: एकूण {total} दूध जमा झाले.",
        "hi": "{name} — {period}: कुल {total} दूध जमा हुआ।",
        "mr-Latn": "{name} — {period}: ekun {total} dudh jama zala.",
        "hi-Latn": "{name} — {period}: total {total} doodh jama hua.",
    },
    "customer_milk_none": {
        "en": "No milk entry found for {name} {period}.",
        "mr": "{name} यांची {period} दुधाची नोंद सापडली नाही.",
        "hi": "{name} की {period} दूध की एंट्री नहीं मिली।",
        "mr-Latn": "{name} yanchi {period} dudhachi nond sapadli nahi.",
        "hi-Latn": "{name} ki {period} doodh ki entry nahi mili.",
    },
    "trend_head": {
        "en": "Date-wise milk {period}: total {total}, average {avg} per collection day.",
        "mr": "{period} तारखेनुसार दूध: एकूण {total}, दररोज सरासरी {avg}.",
        "hi": "{period} तारीख के अनुसार दूध: कुल {total}, रोज़ औसत {avg}।",
        "mr-Latn": "{period} tarkhenusar dudh: ekun {total}, roj sarasari {avg}.",
        "hi-Latn": "{period} date-wise doodh: total {total}, roz average {avg}.",
    },
    "compare": {
        "en": "{p1}: {a} · {p2}: {b}. {p1} is {diff} {dir} ({pct}).",
        "mr": "{p1}: {a} · {p2}: {b}. {p1} {diff} {dir} ({pct}).",
        "hi": "{p1}: {a} · {p2}: {b}. {p1} {diff} {dir} ({pct})।",
        "mr-Latn": "{p1}: {a} · {p2}: {b}. {p1} {diff} {dir} ({pct}).",
        "hi-Latn": "{p1}: {a} · {p2}: {b}. {p1} {diff} {dir} ({pct}).",
    },
    "compare_equal": {
        "en": "{p1} and {p2}: the same, {a} each.", "mr": "{p1} आणि {p2}: दोन्ही वेळा {a}.",
        "hi": "{p1} और {p2}: दोनों बार {a}।", "mr-Latn": "{p1} ani {p2}: donhi vela {a}.",
        "hi-Latn": "{p1} aur {p2}: dono baar {a}.",
    },
    "more": {"en": "more", "mr": "जास्त", "hi": "ज़्यादा", "mr-Latn": "jast", "hi-Latn": "zyada"},
    "less": {"en": "less", "mr": "कमी", "hi": "कम", "mr-Latn": "kami", "hi-Latn": "kam"},
    "top": {
        "en": "Customers with the most milk {period} ({suppliers} supplied, total {total}):",
        "mr": "{period} सर्वात जास्त दूध देणारे ग्राहक ({suppliers} ग्राहकांनी दूध दिले, एकूण {total}):",
        "hi": "{period} सबसे ज़्यादा दूध देने वाले ग्राहक ({suppliers} ग्राहकों ने दूध दिया, कुल {total}):",
        "mr-Latn": "{period} sarvat jast dudh denare grahak ({suppliers} grahakanni dudh dile, ekun {total}):",
        "hi-Latn": "{period} sabse zyada doodh dene wale customers ({suppliers} ne doodh diya, total {total}):",
    },
    "bottom": {
        "en": "Customers with the least milk {period} (among {suppliers} who supplied):",
        "mr": "{period} सर्वात कमी दूध देणारे ग्राहक ({suppliers} पैकी):",
        "hi": "{period} सबसे कम दूध देने वाले ग्राहक ({suppliers} में से):",
        "mr-Latn": "{period} sarvat kami dudh denare grahak ({suppliers} paiki):",
        "hi-Latn": "{period} sabse kam doodh dene wale customers ({suppliers} mein se):",
    },
    "pending_fsn": {
        "en": "{n} FAT/SNF entries are saved but not finalised ({period}).",
        "mr": "{n} FAT/SNF नोंदी सेव्ह आहेत पण अंतिम (Final) केलेल्या नाहीत ({period}).",
        "hi": "{n} FAT/SNF एंट्री सेव हैं पर फाइनल नहीं की गईं ({period})।",
        "mr-Latn": "{n} FAT/SNF nondi save ahet pan final kelelya nahit ({period}).",
        "hi-Latn": "{n} FAT/SNF entries save hain par final nahi ki gayi ({period}).",
    },
    "pending_fsn_none": {
        "en": "Every FAT/SNF entry {period} is finalised.",
        "mr": "{period} सर्व FAT/SNF नोंदी अंतिम झाल्या आहेत.",
        "hi": "{period} सभी FAT/SNF एंट्री फाइनल हैं।",
        "mr-Latn": "{period} sarv FAT/SNF nondi final zalya ahet.",
        "hi-Latn": "{period} sabhi FAT/SNF entries final hain.",
    },
    "pending_missing": {
        "en": "{n} of {total} customers have no milk entry {period}{slot}.",
        "mr": "{total} पैकी {n} ग्राहकांची {period}{slot} दुधाची नोंद नाही.",
        "hi": "{total} में से {n} ग्राहकों की {period}{slot} दूध एंट्री नहीं है।",
        "mr-Latn": "{total} paiki {n} grahakanchi {period}{slot} dudhachi nond nahi.",
        "hi-Latn": "{total} mein se {n} customers ki {period}{slot} milk entry nahi hai.",
    },
    "pending_all_entered": {
        "en": "Every customer has a milk entry {period}{slot}.",
        "mr": "{period}{slot} सर्व ग्राहकांची दुधाची नोंद झाली आहे.",
        "hi": "{period}{slot} सभी ग्राहकों की दूध एंट्री हो गई है।",
        "mr-Latn": "{period}{slot} sarv grahakanchi dudhachi nond zali ahe.",
        "hi-Latn": "{period}{slot} sabhi customers ki milk entry ho gayi hai.",
    },
    "pending_note": {
        "en": "A missing entry is not always pending (a customer may not have brought milk). Entries still waiting on a phone (offline) are not visible to me — check the header's sync status.",
        "mr": "नोंद नसणे म्हणजे नेहमी बाकी असे नाही (ग्राहकाने दूध आणले नसेल). फोनवर (ऑफलाइन) थांबलेल्या नोंदी मला दिसत नाहीत — वरच्या sync स्थितीत तपासा.",
        "hi": "एंट्री न होना हमेशा बाकी नहीं होता (ग्राहक ने दूध न दिया हो)। फोन पर (ऑफ़लाइन) रुकी एंट्री मुझे नहीं दिखतीं — ऊपर sync स्थिति देखें।",
        "mr-Latn": "Nond nasne mhanje nehmi baki ase nahi (grahakane dudh aanle nasel). Phonevar (offline) thamblelya nondi mala distat nahit — varchya sync status madhe tapasa.",
        "hi-Latn": "Entry na hona hamesha pending nahi hota (customer ne doodh na diya ho). Phone par (offline) ruki entries mujhe nahi dikhti — upar sync status dekhein.",
    },
    "advances": {
        "en": "{period}: {total} advance given to {customers} customers ({count} entries).",
        "mr": "{period} {customers} ग्राहकांना एकूण {total} ॲडव्हान्स दिला ({count} नोंदी).",
        "hi": "{period} {customers} ग्राहकों को कुल {total} एडवांस दिया गया ({count} एंट्री)।",
        "mr-Latn": "{period} {customers} grahakanna ekun {total} advance dila ({count} nondi).",
        "hi-Latn": "{period} {customers} customers ko total {total} advance diya gaya ({count} entries).",
    },
    "advances_none": {
        "en": "No advance was given {period}.", "mr": "{period} कोणालाही ॲडव्हान्स दिलेला नाही.",
        "hi": "{period} किसी को एडवांस नहीं दिया गया।", "mr-Latn": "{period} konalahi advance dilela nahi.",
        "hi-Latn": "{period} kisi ko advance nahi diya gaya.",
    },
    "deductions": {
        "en": "{period}: {total} advance deducted from {customers} customers ({count} entries).",
        "mr": "{period} {customers} ग्राहकांकडून एकूण {total} ॲडव्हान्स कपात झाली ({count} नोंदी).",
        "hi": "{period} {customers} ग्राहकों से कुल {total} एडवांस कटौती हुई ({count} एंट्री)।",
        "mr-Latn": "{period} {customers} grahakankadun ekun {total} advance kapat zali ({count} nondi).",
        "hi-Latn": "{period} {customers} customers se total {total} advance katauti hui ({count} entries).",
    },
    "deductions_none": {
        "en": "No advance deduction {period}.", "mr": "{period} कोणतीही ॲडव्हान्स कपात झाली नाही.",
        "hi": "{period} कोई एडवांस कटौती नहीं हुई।", "mr-Latn": "{period} kontihi advance kapat zali nahi.",
        "hi-Latn": "{period} koi advance katauti nahi hui.",
    },
    "outstanding": {
        "en": "Outstanding advance as of {date}: {total} with {customers} customers.",
        "mr": "{date} पर्यंत बाकी ॲडव्हान्स: {customers} ग्राहकांकडे एकूण {total}.",
        "hi": "{date} तक बकाया एडवांस: {customers} ग्राहकों पर कुल {total}।",
        "mr-Latn": "{date} paryant baki advance: {customers} grahakankade ekun {total}.",
        "hi-Latn": "{date} tak baki advance: {customers} customers par total {total}.",
    },
    "outstanding_none": {
        "en": "No customer has an outstanding advance (as of {date}).",
        "mr": "{date} पर्यंत कोणाकडेही ॲडव्हान्स बाकी नाही.",
        "hi": "{date} तक किसी पर एडवांस बकाया नहीं है।",
        "mr-Latn": "{date} paryant konakadehi advance baki nahi.",
        "hi-Latn": "{date} tak kisi par advance baki nahi hai.",
    },
    "customer_advance": {
        "en": "{name}: remaining advance {balance} as of {date} (given {adv}, deducted {ded}).",
        "mr": "{name}: {date} पर्यंत बाकी ॲडव्हान्स {balance} (दिला {adv}, कपात {ded}).",
        "hi": "{name}: {date} तक बकाया एडवांस {balance} (दिया {adv}, कटौती {ded})।",
        "mr-Latn": "{name}: {date} paryant baki advance {balance} (dila {adv}, kapat {ded}).",
        "hi-Latn": "{name}: {date} tak baki advance {balance} (diya {adv}, katauti {ded}).",
    },
    "customer_advance_none": {
        "en": "{name} has no advance records.", "mr": "{name} यांच्या ॲडव्हान्सच्या नोंदी नाहीत.",
        "hi": "{name} के एडवांस का कोई रिकॉर्ड नहीं है।", "mr-Latn": "{name} yanchya advance chya nondi nahit.",
        "hi-Latn": "{name} ka koi advance record nahi hai.",
    },
    "food": {
        "en": "{who}{period}: {qty} food sacks to {customers} customers{amount}.",
        "mr": "{who}{period} {customers} ग्राहकांना {qty} पेंड/खाद्य पोती दिली{amount}.",
        "hi": "{who}{period} {customers} ग्राहकों को {qty} दाना/खाद्य बोरी दी गईं{amount}।",
        "mr-Latn": "{who}{period} {customers} grahakanna {qty} pend/khadya pote dile{amount}.",
        "hi-Latn": "{who}{period} {customers} customers ko {qty} food sack diye gaye{amount}.",
    },
    "food_amount": {"en": ", amount {amount}", "mr": ", रक्कम {amount}", "hi": ", रकम {amount}",
                    "mr-Latn": ", rakkam {amount}", "hi-Latn": ", rakam {amount}"},
    "food_none": {
        "en": "{who}No food sack was given {period}.", "mr": "{who}{period} पेंड/खाद्य दिलेले नाही.",
        "hi": "{who}{period} कोई दाना/खाद्य नहीं दिया गया।", "mr-Latn": "{who}{period} pend/khadya dilele nahi.",
        "hi-Latn": "{who}{period} koi food sack nahi diya gaya.",
    },
    "payments": {
        "en": "{period}: payable to {customers} customers is {final} (milk {milk} − food sack {food} − advance deducted {ded}). Advance still outstanding afterwards: {rem}.",
        "mr": "{period}: {customers} ग्राहकांना देय रक्कम {final} (दूध {milk} − पेंड {food} − ॲडव्हान्स कपात {ded}). त्यानंतर बाकी ॲडव्हान्स: {rem}.",
        "hi": "{period}: {customers} ग्राहकों को देय रकम {final} (दूध {milk} − दाना {food} − एडवांस कटौती {ded})। उसके बाद बकाया एडवांस: {rem}।",
        "mr-Latn": "{period}: {customers} grahakanna dey rakkam {final} (dudh {milk} − pend {food} − advance kapat {ded}). Tyanantar baki advance: {rem}.",
        "hi-Latn": "{period}: {customers} customers ko dey rakam {final} (doodh {milk} − food {food} − advance katauti {ded}). Uske baad baki advance: {rem}.",
    },
    "payments_none": {
        "en": "There is nothing to pay {period}: no milk, food sack or deduction was recorded.",
        "mr": "{period} देय रक्कम नाही: दूध, पेंड किंवा कपात नोंदलेली नाही.",
        "hi": "{period} कोई देय रकम नहीं: दूध, दाना या कटौती दर्ज नहीं है।",
        "mr-Latn": "{period} dey rakkam nahi: dudh, pend kiva kapat nondleli nahi.",
        "hi-Latn": "{period} koi dey rakam nahi: doodh, food ya katauti record nahi hai.",
    },
    "statement": {
        "en": "{name} — {period}: milk {litres} = {milk}; food sack {food}; advance deducted {ded}; payable {final}. Remaining advance: {rem}.",
        "mr": "{name} — {period}: दूध {litres} = {milk}; पेंड {food}; ॲडव्हान्स कपात {ded}; देय रक्कम {final}. बाकी ॲडव्हान्स: {rem}.",
        "hi": "{name} — {period}: दूध {litres} = {milk}; दाना {food}; एडवांस कटौती {ded}; देय रकम {final}। बकाया एडवांस: {rem}।",
        "mr-Latn": "{name} — {period}: dudh {litres} = {milk}; pend {food}; advance kapat {ded}; dey rakkam {final}. Baki advance: {rem}.",
        "hi-Latn": "{name} — {period}: doodh {litres} = {milk}; food {food}; advance katauti {ded}; dey rakam {final}. Baki advance: {rem}.",
    },
    "fsn_type": {
        "en": "{type}: {litres}, average FAT {fat}, SNF {snf}{rate} — {entries} entries",
        "mr": "{type}: {litres}, सरासरी FAT {fat}, SNF {snf}{rate} — {entries} नोंदी",
        "hi": "{type}: {litres}, औसत FAT {fat}, SNF {snf}{rate} — {entries} एंट्री",
        "mr-Latn": "{type}: {litres}, sarasari FAT {fat}, SNF {snf}{rate} — {entries} nondi",
        "hi-Latn": "{type}: {litres}, average FAT {fat}, SNF {snf}{rate} — {entries} entries",
    },
    "fsn_rate_part": {"en": ", average rate {rate}/L", "mr": ", सरासरी दर {rate}/लि.",
                      "hi": ", औसत दर {rate}/ली.", "mr-Latn": ", sarasari dar {rate}/L",
                      "hi-Latn": ", average rate {rate}/L"},
    "fsn_head": {
        "en": "FAT/SNF {who}{period}:", "mr": "{who}{period} FAT/SNF:", "hi": "{who}{period} FAT/SNF:",
        "mr-Latn": "{who}{period} FAT/SNF:", "hi-Latn": "{who}{period} FAT/SNF:",
    },
    "fsn_none": {
        "en": "No FAT/SNF entries {who}{period}.", "mr": "{who}{period} FAT/SNF नोंदी नाहीत.",
        "hi": "{who}{period} कोई FAT/SNF एंट्री नहीं है।", "mr-Latn": "{who}{period} FAT/SNF nondi nahit.",
        "hi-Latn": "{who}{period} koi FAT/SNF entry nahi hai.",
    },
    "fsn_rate": {
        "en": "{type} milk, FAT {fat} / SNF {snf} on {date}: {rate} per litre ({source}).",
        "mr": "{type} दूध, FAT {fat} / SNF {snf} ({date}): दर {rate} प्रति लिटर ({source}).",
        "hi": "{type} दूध, FAT {fat} / SNF {snf} ({date}): दर {rate} प्रति लीटर ({source})।",
        "mr-Latn": "{type} dudh, FAT {fat} / SNF {snf} ({date}): dar {rate} prati litre ({source}).",
        "hi-Latn": "{type} doodh, FAT {fat} / SNF {snf} ({date}): rate {rate} per litre ({source}).",
    },
    "fsn_fixed": {"en": "customer's fixed rate", "mr": "ग्राहक निश्चित दर", "hi": "ग्राहक का निश्चित दर",
                  "mr-Latn": "grahak nishchit dar", "hi-Latn": "customer ka fixed rate"},
    "fsn_rate_no_chart": {
        "en": "{type}: there is no active rate chart for {date}.",
        "mr": "{type}: {date} साठी सक्रिय दर चार्ट नाही.",
        "hi": "{type}: {date} के लिए कोई सक्रिय दर चार्ट नहीं है।",
        "mr-Latn": "{type}: {date} sathi sakriya dar chart nahi.",
        "hi-Latn": "{type}: {date} ke liye koi active rate chart nahi hai.",
    },
    "fsn_rate_no_cell": {
        "en": "{type}: the active chart has no rate for FAT {fat} / SNF {snf} (DairyPro uses exact values only).",
        "mr": "{type}: सक्रिय चार्टमध्ये FAT {fat} / SNF {snf} साठी दर नाही (DairyPro अचूक मूल्यच वापरते).",
        "hi": "{type}: सक्रिय चार्ट में FAT {fat} / SNF {snf} का दर नहीं है (DairyPro सिर्फ़ सटीक मान लेता है)।",
        "mr-Latn": "{type}: sakriya chartmadhye FAT {fat} / SNF {snf} sathi dar nahi (DairyPro achuk value vaparte).",
        "hi-Latn": "{type}: active chart mein FAT {fat} / SNF {snf} ka rate nahi hai (DairyPro sirf exact value leta hai).",
    },
    "rates_general": {
        "en": "Litre-rate milk rates on {date}: {list}.", "mr": "{date} चे दूध दर (लिटर-दर): {list}.",
        "hi": "{date} के दूध दर (लीटर-दर): {list}।", "mr-Latn": "{date} che dudh dar (litre-dar): {list}.",
        "hi-Latn": "{date} ke milk rate (litre-rate): {list}.",
    },
    "rates_none": {
        "en": "No litre-rate milk rate is set yet (Milk Rate page).",
        "mr": "अजून लिटर-दर दूध दर सेट केलेला नाही ('दूध दर' पान).",
        "hi": "अभी लीटर-दर दूध दर सेट नहीं है ('दूध दर' पेज)।",
        "mr-Latn": "Ajun litre-dar dudh dar set kelela nahi ('Dudh dar' pan).",
        "hi-Latn": "Abhi litre-rate milk rate set nahi hai ('Dudh dar' page).",
    },
    "rates_mode_fsn": {
        "en": "FAT/SNF mode is ON: the rate comes from the active FAT/SNF chart for each entry's FAT and SNF.",
        "mr": "FAT/SNF पद्धत चालू आहे: प्रत्येक नोंदीचा दर FAT व SNF नुसार सक्रिय चार्टमधून येतो.",
        "hi": "FAT/SNF मोड चालू है: हर एंट्री का दर FAT और SNF के अनुसार सक्रिय चार्ट से आता है।",
        "mr-Latn": "FAT/SNF paddhat chalu ahe: pratyek nondicha dar FAT va SNF nusar sakriya chartmadhun yeto.",
        "hi-Latn": "FAT/SNF mode on hai: har entry ka rate FAT aur SNF ke hisab se active chart se aata hai.",
    },
    "rates_charts": {
        "en": "Active charts: {list}.", "mr": "सक्रिय चार्ट: {list}.", "hi": "सक्रिय चार्ट: {list}।",
        "mr-Latn": "Sakriya chart: {list}.", "hi-Latn": "Active charts: {list}.",
    },
    "rates_customer": {
        "en": "{name}: cow {cow}/L, buffalo {buffalo}/L (litre-rate system, customer rate if set, otherwise the normal rate).",
        "mr": "{name}: गाय {cow}/लि., म्हैस {buffalo}/लि. (लिटर-दर; ग्राहक दर असल्यास तो, नाहीतर सामान्य दर).",
        "hi": "{name}: गाय {cow}/ली., भैंस {buffalo}/ली. (लीटर-दर; ग्राहक दर हो तो वह, वरना सामान्य दर)।",
        "mr-Latn": "{name}: gay {cow}/L, mhais {buffalo}/L (litre-dar; grahak dar asel tar to, nahitar samanya dar).",
        "hi-Latn": "{name}: gaay {cow}/L, bhains {buffalo}/L (litre-rate; customer rate ho to wahi, warna normal rate).",
    },
    "rates_customer_fixed": {
        "en": "{name} has a fixed FAT/SNF-system rate: cow {cow}, buffalo {buffalo}.",
        "mr": "{name} यांचा FAT/SNF पद्धतीत निश्चित दर: गाय {cow}, म्हैस {buffalo}.",
        "hi": "{name} का FAT/SNF में निश्चित दर: गाय {cow}, भैंस {buffalo}।",
        "mr-Latn": "{name} yancha FAT/SNF paddhatit nishchit dar: gay {cow}, mhais {buffalo}.",
        "hi-Latn": "{name} ka FAT/SNF mein fixed rate: gaay {cow}, bhains {buffalo}.",
    },
    "food_rates": {
        "en": "Food sack items: {list}.", "mr": "पेंड/खाद्य प्रकार: {list}.", "hi": "दाना/खाद्य प्रकार: {list}।",
        "mr-Latn": "Pend/khadya prakar: {list}.", "hi-Latn": "Food sack items: {list}.",
    },
    "food_rates_none": {
        "en": "No active food sack rate is set (Food Rate page).", "mr": "सक्रिय खाद्य दर नाही ('खाद्य दर' पान).",
        "hi": "कोई सक्रिय खाद्य दर नहीं है ('खाद्य दर' पेज)।", "mr-Latn": "Sakriya khadya dar nahi ('Khadya dar' pan).",
        "hi-Latn": "Koi active food rate nahi hai ('Khadya dar' page).",
    },
    "mode_on": {
        "en": "FAT/SNF mode is ON. Milk is entered with FAT and SNF and priced from the active rate chart.",
        "mr": "FAT/SNF पद्धत चालू (ON) आहे. दूध FAT व SNF सह नोंदवले जाते आणि दर सक्रिय चार्टमधून येतो.",
        "hi": "FAT/SNF मोड चालू (ON) है। दूध FAT और SNF के साथ दर्ज होता है और दर सक्रिय चार्ट से आता है।",
        "mr-Latn": "FAT/SNF paddhat chalu (ON) ahe. Dudh FAT va SNF sah nondavle jate ani dar sakriya chartmadhun yeto.",
        "hi-Latn": "FAT/SNF mode ON hai. Doodh FAT aur SNF ke saath darj hota hai aur rate active chart se aata hai.",
    },
    "mode_off": {
        "en": "FAT/SNF mode is OFF: the litre × rate system is used. It can be switched in Settings → Milk Calculation Mode.",
        "mr": "FAT/SNF पद्धत बंद (OFF) आहे: लिटर × दर पद्धत वापरली जाते. Settings → Milk Calculation Mode मध्ये बदलता येते.",
        "hi": "FAT/SNF मोड बंद (OFF) है: लीटर × दर पद्धति चलती है। Settings → Milk Calculation Mode में बदल सकते हैं।",
        "mr-Latn": "FAT/SNF paddhat band (OFF) ahe: litre × dar paddhat vaparli jate. Settings → Milk Calculation Mode madhe badalta yete.",
        "hi-Latn": "FAT/SNF mode OFF hai: litre × rate system chalta hai. Settings → Milk Calculation Mode mein badal sakte hain.",
    },
    "customer_count": {
        "en": "You have {total} customers: cow {cow}, buffalo {buffalo}, both {both}.",
        "mr": "तुमच्याकडे एकूण {total} ग्राहक आहेत: गाय {cow}, म्हैस {buffalo}, दोन्ही {both}.",
        "hi": "आपके पास कुल {total} ग्राहक हैं: गाय {cow}, भैंस {buffalo}, दोनों {both}।",
        "mr-Latn": "Tumchyakade ekun {total} grahak ahet: gay {cow}, mhais {buffalo}, donhi {both}.",
        "hi-Latn": "Aapke paas total {total} customers hain: gaay {cow}, bhains {buffalo}, dono {both}.",
    },
    "customer_list": {
        "en": "Your customers ({total}){more}:", "mr": "तुमचे ग्राहक ({total}){more}:",
        "hi": "आपके ग्राहक ({total}){more}:", "mr-Latn": "Tumche grahak ({total}){more}:",
        "hi-Latn": "Aapke customers ({total}){more}:",
    },
    "list_more": {"en": ", first {n} shown — see Customer List", "mr": ", पहिले {n} दाखवले — 'ग्राहक यादी' पहा",
                  "hi": ", पहले {n} दिखाए — 'ग्राहक सूची' देखें", "mr-Latn": ", pahile {n} dakhavle — 'Grahak yadi' paha",
                  "hi-Latn": ", pehle {n} dikhaye — 'Customer list' dekhein"},
    "customer_info": {
        "en": "Customer no. {id}: {name} · milk type {type}{extra} · last milk entry: {last}.",
        "mr": "ग्राहक क्र. {id}: {name} · दूध प्रकार {type}{extra} · शेवटची दूध नोंद: {last}.",
        "hi": "ग्राहक क्र. {id}: {name} · दूध प्रकार {type}{extra} · आखिरी दूध एंट्री: {last}।",
        "mr-Latn": "Grahak kr. {id}: {name} · dudh prakar {type}{extra} · shevatchi dudh nond: {last}.",
        "hi-Latn": "Customer no. {id}: {name} · milk type {type}{extra} · last milk entry: {last}.",
    },
    "staff": {
        "en": "You have {total} staff ({active} active): {drivers} drivers, {managers} managers.",
        "mr": "तुमच्याकडे {total} स्टाफ आहेत ({active} सक्रिय): {drivers} ड्रायव्हर, {managers} मॅनेजर.",
        "hi": "आपके पास {total} स्टाफ हैं ({active} सक्रिय): {drivers} ड्राइवर, {managers} मैनेजर।",
        "mr-Latn": "Tumchyakade {total} staff ahet ({active} sakriya): {drivers} driver, {managers} manager.",
        "hi-Latn": "Aapke paas {total} staff hain ({active} active): {drivers} driver, {managers} manager.",
    },
    "sub_active": {
        "en": "Your plan is active until {date} ({days} days left).",
        "mr": "तुमचा प्लॅन {date} पर्यंत चालू आहे ({days} दिवस बाकी).",
        "hi": "आपका प्लान {date} तक चालू है ({days} दिन बाकी)।",
        "mr-Latn": "Tumcha plan {date} paryant chalu ahe ({days} divas baki).",
        "hi-Latn": "Aapka plan {date} tak chalu hai ({days} din baki).",
    },
    "sub_trial": {
        "en": "You are on the free trial until {date} ({days} days left).",
        "mr": "तुमचा मोफत ट्रायल {date} पर्यंत आहे ({days} दिवस बाकी).",
        "hi": "आपका फ्री ट्रायल {date} तक है ({days} दिन बाकी)।",
        "mr-Latn": "Tumcha free trial {date} paryant ahe ({days} divas baki).",
        "hi-Latn": "Aapka free trial {date} tak hai ({days} din baki).",
    },
    "sub_pending": {
        "en": "A payment is being confirmed. Open Subscription → Check payment status.",
        "mr": "पेमेंटची खात्री होत आहे. Subscription → Check payment status उघडा.",
        "hi": "पेमेंट की पुष्टि हो रही है। Subscription → Check payment status खोलें।",
        "mr-Latn": "Paymentchi khatri hot ahe. Subscription → Check payment status ughda.",
        "hi-Latn": "Payment confirm ho raha hai. Subscription → Check payment status kholein.",
    },
    "sub_expired": {
        "en": "Your subscription is not active. The owner can renew it from Subscription.",
        "mr": "तुमचे सबस्क्रिप्शन सक्रिय नाही. मालक Subscription मधून नूतनीकरण करू शकतात.",
        "hi": "आपका सब्सक्रिप्शन सक्रिय नहीं है। मालिक Subscription से रिन्यू कर सकते हैं।",
        "mr-Latn": "Tumche subscription sakriya nahi. Malak Subscription madhun renew karu shaktat.",
        "hi-Latn": "Aapka subscription active nahi hai. Owner Subscription se renew kar sakte hain.",
    },
    "summary_head": {
        "en": "📊 DairyPro report — {period}", "mr": "📊 DairyPro अहवाल — {period}",
        "hi": "📊 DairyPro रिपोर्ट — {period}", "mr-Latn": "📊 DairyPro report — {period}",
        "hi-Latn": "📊 DairyPro report — {period}",
    },
    "sum_milk": {"en": "🥛 Milk: {total} ({customers} customers)", "mr": "🥛 दूध: {total} ({customers} ग्राहक)",
                 "hi": "🥛 दूध: {total} ({customers} ग्राहक)", "mr-Latn": "🥛 Dudh: {total} ({customers} grahak)",
                 "hi-Latn": "🥛 Doodh: {total} ({customers} customers)"},
    "sum_amount": {"en": "💰 Milk amount: {amount}", "mr": "💰 दुधाची रक्कम: {amount}", "hi": "💰 दूध की रकम: {amount}",
                   "mr-Latn": "💰 Dudhachi rakkam: {amount}", "hi-Latn": "💰 Doodh ki rakam: {amount}"},
    "sum_advance": {"en": "💳 Advance given: {total} · deducted: {ded}", "mr": "💳 ॲडव्हान्स दिला: {total} · कपात: {ded}",
                    "hi": "💳 एडवांस दिया: {total} · कटौती: {ded}", "mr-Latn": "💳 Advance dila: {total} · kapat: {ded}",
                    "hi-Latn": "💳 Advance diya: {total} · katauti: {ded}"},
    "sum_food": {"en": "🌾 Food sacks: {qty}{amount}", "mr": "🌾 पेंड/खाद्य: {qty}{amount}", "hi": "🌾 दाना/खाद्य: {qty}{amount}",
                 "mr-Latn": "🌾 Pend/khadya: {qty}{amount}", "hi-Latn": "🌾 Food sacks: {qty}{amount}"},
    "sum_payable": {"en": "🧾 Payable for the period: {final}", "mr": "🧾 कालावधीची देय रक्कम: {final}",
                    "hi": "🧾 अवधि की देय रकम: {final}", "mr-Latn": "🧾 Kalavadhichi dey rakkam: {final}",
                    "hi-Latn": "🧾 Avadhi ki dey rakam: {final}"},
    "sum_pending": {"en": "⏳ FAT/SNF entries not finalised: {n}", "mr": "⏳ अंतिम न केलेल्या FAT/SNF नोंदी: {n}",
                    "hi": "⏳ फाइनल न की गई FAT/SNF एंट्री: {n}", "mr-Latn": "⏳ Final na kelelya FAT/SNF nondi: {n}",
                    "hi-Latn": "⏳ Final na ki gayi FAT/SNF entries: {n}"},
    "sum_customers": {"en": "👨‍🌾 Customers: {n}", "mr": "👨‍🌾 ग्राहक: {n}", "hi": "👨‍🌾 ग्राहक: {n}",
                      "mr-Latn": "👨‍🌾 Grahak: {n}", "hi-Latn": "👨‍🌾 Customers: {n}"},
    "sum_best_day": {"en": "📈 Best day: {date} ({litres})", "mr": "📈 सर्वात जास्त दूध: {date} ({litres})",
                     "hi": "📈 सबसे ज़्यादा दूध: {date} ({litres})", "mr-Latn": "📈 Sarvat jast dudh: {date} ({litres})",
                     "hi-Latn": "📈 Sabse zyada doodh: {date} ({litres})"},
    # --------------------------------------------------- conversation
    "greeting": {
        "en": "Hello! I am the DairyPro assistant. Ask me about milk collection, customers, advances, food sacks, FAT/SNF, payments or how to use DairyPro.",
        "mr": "नमस्कार! मी DairyPro सहाय्यक आहे. दूध संकलन, ग्राहक, ॲडव्हान्स, पेंड, FAT/SNF, हिशोब किंवा DairyPro कसे वापरायचे याबद्दल विचारा.",
        "hi": "नमस्ते! मैं DairyPro सहायक हूँ। दूध संग्रह, ग्राहक, एडवांस, दाना, FAT/SNF, हिसाब या DairyPro कैसे चलाएँ, इसके बारे में पूछिए।",
        "mr-Latn": "Namaskar! Mi DairyPro sahayyak ahe. Dudh sankalan, grahak, advance, pend, FAT/SNF, hishob kiva DairyPro kase vaparayche yabaddal vichara.",
        "hi-Latn": "Namaste! Main DairyPro assistant hoon. Doodh collection, customers, advance, food sack, FAT/SNF, hisab ya DairyPro kaise chalayein, iske baare mein poochhiye.",
    },
    "thanks": {
        "en": "You're welcome! Ask anytime.", "mr": "आपले स्वागत आहे! केव्हाही विचारा.", "hi": "आपका स्वागत है! कभी भी पूछिए।",
        "mr-Latn": "Aapla swagat ahe! Kevhahi vichara.", "hi-Latn": "Aapka swagat hai! Kabhi bhi poochhiye.",
    },
    "capabilities": {
        "en": "I can read your DairyPro records and explain the app:\n• milk collection (day, slot, cow/buffalo, customer, period, trends, comparisons)\n• pending FAT/SNF entries and customers without an entry\n• advances, deductions and outstanding balances\n• food sacks, payments and customer statements\n• FAT/SNF averages, rates and charts\n• how to use any DairyPro feature\nI cannot change records — I only read them.",
        "mr": "मी तुमच्या DairyPro नोंदी वाचू शकतो आणि ॲप समजावू शकतो:\n• दूध संकलन (दिवस, सकाळ/संध्याकाळ, गाय/म्हैस, ग्राहक, कालावधी, तुलना)\n• अंतिम न केलेल्या FAT/SNF नोंदी आणि नोंद नसलेले ग्राहक\n• ॲडव्हान्स, कपात आणि बाकी रक्कम\n• पेंड, पेमेंट आणि ग्राहकाचा हिशोब\n• FAT/SNF सरासरी, दर आणि चार्ट\n• DairyPro चे कोणतेही फीचर कसे वापरायचे\nमी नोंदी बदलू शकत नाही — फक्त वाचतो.",
        "hi": "मैं आपके DairyPro रिकॉर्ड पढ़ सकता हूँ और ऐप समझा सकता हूँ:\n• दूध संग्रह (दिन, सुबह/शाम, गाय/भैंस, ग्राहक, अवधि, तुलना)\n• फाइनल न की गई FAT/SNF एंट्री और बिना एंट्री वाले ग्राहक\n• एडवांस, कटौती और बकाया\n• दाना, भुगतान और ग्राहक का हिसाब\n• FAT/SNF औसत, दर और चार्ट\n• DairyPro का कोई भी फीचर कैसे चलाएँ\nमैं रिकॉर्ड बदल नहीं सकता — सिर्फ़ पढ़ता हूँ।",
        "mr-Latn": "Mi tumchya DairyPro nondi vachu shakto ani app samjavu shakto:\n• dudh sankalan (divas, sakal/sandhyakal, gay/mhais, grahak, kalavadhi, tulna)\n• final na kelelya FAT/SNF nondi ani nond naslele grahak\n• advance, kapat ani baki rakkam\n• pend, payment ani grahakacha hishob\n• FAT/SNF sarasari, dar ani chart\n• DairyPro che konatehi feature kase vaparayche\nMi nondi badlu shakat nahi — fakt vachto.",
        "hi-Latn": "Main aapke DairyPro records padh sakta hoon aur app samjha sakta hoon:\n• doodh collection (din, subah/shaam, gaay/bhains, customer, period, comparison)\n• final na ki gayi FAT/SNF entries aur bina entry wale customers\n• advance, katauti aur baki\n• food sack, payment aur customer ka hisab\n• FAT/SNF average, rate aur chart\n• DairyPro ka koi bhi feature kaise chalayein\nMain records badal nahi sakta — sirf padhta hoon.",
    },
    "security": {
        "en": "I can only show this dairy's own records, and I cannot share system settings, passwords, keys or other dairies' data.",
        "mr": "मी फक्त या डेअरीच्याच नोंदी दाखवू शकतो. सिस्टीम सेटिंग्ज, पासवर्ड, की किंवा इतर डेअरीची माहिती देऊ शकत नाही.",
        "hi": "मैं सिर्फ़ इसी डेयरी के रिकॉर्ड दिखा सकता हूँ। सिस्टम सेटिंग, पासवर्ड, की या दूसरी डेयरी का डेटा नहीं दे सकता।",
        "mr-Latn": "Mi fakt ya dairychyach nondi dakhvu shakto. System settings, password, key kiva itar dairychi mahiti deu shakat nahi.",
        "hi-Latn": "Main sirf isi dairy ke records dikha sakta hoon. System settings, password, key ya doosri dairy ka data nahi de sakta.",
    },
    "write_refusal": {
        "en": "I can explain how to perform this action in DairyPro, but I cannot modify your records through the chatbot currently.",
        "mr": "हे DairyPro मध्ये कसे करायचे ते मी सांगू शकतो, पण सध्या चॅटबॉटमधून मी तुमच्या नोंदी बदलू शकत नाही.",
        "hi": "यह DairyPro में कैसे करें, मैं बता सकता हूँ, पर अभी चैटबॉट से मैं आपके रिकॉर्ड नहीं बदल सकता।",
        "mr-Latn": "He DairyPro madhe kase karayche te mi sangu shakto, pan sadhya chatbot madhun mi tumchya nondi badlu shakat nahi.",
        "hi-Latn": "Yeh DairyPro mein kaise karein, main bata sakta hoon, par abhi chatbot se main aapke records nahi badal sakta.",
    },
    "unknown": {
        "en": "Sorry, I did not understand. You can ask, for example: “How much milk was collected today?”, “Ramesh Patil's milk this month”, “Who got an advance today?” or “How do I add a customer?”",
        "mr": "माफ करा, मला समजले नाही. उदाहरणार्थ विचारा: “आज एकूण दूध किती जमा झाले?”, “रमेश पाटील यांचे या महिन्याचे दूध”, “आज कोणाला ॲडव्हान्स दिला?” किंवा “नवीन ग्राहक कसा जोडायचा?”",
        "hi": "माफ़ कीजिए, मैं समझ नहीं पाया। जैसे पूछिए: “आज कुल कितना दूध आया?”, “रमेश पाटील का इस महीने का दूध”, “आज किसे एडवांस दिया?” या “नया ग्राहक कैसे जोड़ें?”",
        "mr-Latn": "Maaf kara, mala samajle nahi. Udaharanartha vichara: “Aaj ekun dudh kiti jama zala?”, “Ramesh Patil cha ya mahinyacha dudh”, “Aaj konala advance dila?” kiva “Navin grahak kasa jodaycha?”",
        "hi-Latn": "Maaf kijiye, main samajh nahi paaya. Jaise poochhiye: “Aaj total kitna doodh aaya?”, “Ramesh Patil ka is mahine ka doodh”, “Aaj kise advance diya?” ya “Naya customer kaise add karein?”",
    },
    "which_customer": {
        "en": "Which customer? Several match “{query}” — please choose:",
        "mr": "कोणते ग्राहक? “{query}” शी अनेक नावे जुळतात — कृपया निवडा:",
        "hi": "कौन से ग्राहक? “{query}” से कई नाम मिलते हैं — कृपया चुनें:",
        "mr-Latn": "Konte grahak? “{query}” shi anek nave julatat — krupaya nivda:",
        "hi-Latn": "Kaun se customer? “{query}” se kai naam milte hain — please chunein:",
    },
    "need_customer": {
        "en": "For which customer? Type the name or the customer number.",
        "mr": "कोणत्या ग्राहकासाठी? नाव किंवा ग्राहक क्रमांक लिहा.",
        "hi": "किस ग्राहक के लिए? नाम या ग्राहक नंबर लिखें।",
        "mr-Latn": "Konatya grahakasathi? Naav kiva grahak kramank liha.",
        "hi-Latn": "Kis customer ke liye? Naam ya customer number likhein.",
    },
    "customer_not_found": {
        "en": "I could not find a customer named “{query}” in your dairy. Check the spelling or use the customer number.",
        "mr": "तुमच्या डेअरीत “{query}” नावाचा ग्राहक सापडला नाही. स्पेलिंग तपासा किंवा ग्राहक क्रमांक वापरा.",
        "hi": "आपकी डेयरी में “{query}” नाम का ग्राहक नहीं मिला। स्पेलिंग जाँचें या ग्राहक नंबर लिखें।",
        "mr-Latn": "Tumchya dairyt “{query}” navacha grahak sapadla nahi. Spelling tapasa kiva grahak kramank vapra.",
        "hi-Latn": "Aapki dairy mein “{query}” naam ka customer nahi mila. Spelling check karein ya customer number likhein.",
    },
    "number_not_found": {
        "en": "There is no customer number {n} in your dairy.", "mr": "तुमच्या डेअरीत ग्राहक क्रमांक {n} नाही.",
        "hi": "आपकी डेयरी में ग्राहक नंबर {n} नहीं है।", "mr-Latn": "Tumchya dairyt grahak kramank {n} nahi.",
        "hi-Latn": "Aapki dairy mein customer number {n} nahi hai.",
    },
    "owner_only": {
        "en": "Money details (amounts, payments, advances, rates) are available to the dairy owner only.",
        "mr": "रक्कम, पेमेंट, ॲडव्हान्स आणि दर यांची माहिती फक्त डेअरी मालकाला उपलब्ध आहे.",
        "hi": "रकम, भुगतान, एडवांस और दर की जानकारी केवल डेयरी मालिक के लिए है।",
        "mr-Latn": "Rakkam, payment, advance ani dar yanchi mahiti fakt dairy malkala uplabdh ahe.",
        "hi-Latn": "Rakam, payment, advance aur rate ki jankari sirf dairy owner ke liye hai.",
    },
    "future": {
        "en": "That date is in the future, so there are no records for it yet.",
        "mr": "ती तारीख भविष्यातील आहे, त्यामुळे अजून नोंदी नाहीत.",
        "hi": "वह तारीख भविष्य की है, इसलिए अभी कोई रिकॉर्ड नहीं है।",
        "mr-Latn": "Ti tarikh bhavishyatil ahe, tyamule ajun nondi nahit.",
        "hi-Latn": "Woh date future ki hai, isliye abhi koi record nahi hai.",
    },
    "too_long": {
        "en": "Please choose a period of at most 366 days.", "mr": "कृपया जास्तीत जास्त 366 दिवसांचा कालावधी निवडा.",
        "hi": "कृपया अधिकतम 366 दिनों की अवधि चुनें।", "mr-Latn": "Krupaya jastit jast 366 divsancha kalavadhi nivda.",
        "hi-Latn": "Please maximum 366 din ki period chunein.",
    },
    "invalid_date": {
        "en": "That date does not look valid. Please write it as DD/MM/YYYY.",
        "mr": "ती तारीख योग्य वाटत नाही. कृपया DD/MM/YYYY असे लिहा.",
        "hi": "वह तारीख सही नहीं लगती। कृपया DD/MM/YYYY लिखें।",
        "mr-Latn": "Ti tarikh yogya vatat nahi. Krupaya DD/MM/YYYY ase liha.",
        "hi-Latn": "Woh date sahi nahi lagti. Please DD/MM/YYYY likhein.",
    },
    "need_fat_snf": {
        "en": "Please give both values, for example “cow fat 4.5 snf 8.5 rate”.",
        "mr": "कृपया दोन्ही मूल्ये द्या, उदा. “गाय fat 4.5 snf 8.5 दर”.",
        "hi": "कृपया दोनों मान दें, जैसे “गाय fat 4.5 snf 8.5 रेट”।",
        "mr-Latn": "Krupaya donhi value dya, udā. “gay fat 4.5 snf 8.5 dar”.",
        "hi-Latn": "Please dono value dein, jaise “gaay fat 4.5 snf 8.5 rate”.",
    },
    "compare_need": {
        "en": "Which two days or periods should I compare? For example “compare today and yesterday”.",
        "mr": "कोणत्या दोन दिवसांची/कालावधींची तुलना करू? उदा. “आज आणि कालची तुलना”.",
        "hi": "किन दो दिनों/अवधियों की तुलना करूँ? जैसे “आज और कल की तुलना”।",
        "mr-Latn": "Konatya don divsanchi tulna karu? Uda. “aaj ani kal chi tulna”.",
        "hi-Latn": "Kin do dino ki tulna karun? Jaise “aaj aur kal ki tulna”.",
    },
    "kb_none": {
        "en": "I could not find this in the DairyPro guide, so I won't guess. Please contact DairyPro support ({support}).",
        "mr": "हे DairyPro मार्गदर्शिकेत सापडले नाही, म्हणून मी अंदाज लावणार नाही. कृपया DairyPro सपोर्टशी संपर्क करा ({support}).",
        "hi": "यह DairyPro गाइड में नहीं मिला, इसलिए मैं अंदाज़ा नहीं लगाऊँगा। कृपया DairyPro सपोर्ट से संपर्क करें ({support})।",
        "mr-Latn": "He DairyPro guide madhe sapadle nahi, mhanun mi andaj lavnar nahi. Krupaya DairyPro support shi samparka kara ({support}).",
        "hi-Latn": "Yeh DairyPro guide mein nahi mila, isliye main andaza nahi lagaunga. Please DairyPro support se contact karein ({support}).",
    },
    "error": {
        "en": "Sorry, I could not read your records right now. Please try again in a moment.",
        "mr": "माफ करा, सध्या नोंदी वाचता आल्या नाहीत. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.",
        "hi": "माफ़ कीजिए, अभी रिकॉर्ड नहीं पढ़ पाया। कृपया थोड़ी देर बाद फिर कोशिश करें।",
        "mr-Latn": "Maaf kara, sadhya nondi vachta aalya nahit. Krupaya thodya velane punha prayatna kara.",
        "hi-Latn": "Maaf kijiye, abhi records nahi padh paaya. Please thodi der baad phir try karein.",
    },
    "default_period": {
        "en": "(No date given, so I used {period}.)", "mr": "(तारीख दिली नाही, म्हणून {period} घेतले.)",
        "hi": "(तारीख नहीं दी, इसलिए {period} लिया।)", "mr-Latn": "(Tarikh dili nahi, mhanun {period} ghetle.)",
        "hi-Latn": "(Date nahi di, isliye {period} liya.)",
    },
}

COLUMNS = {
    "customer": {"en": "Customer", "mr": "ग्राहक", "hi": "ग्राहक", "mr-Latn": "Grahak", "hi-Latn": "Customer"},
    "no": {"en": "No.", "mr": "क्र.", "hi": "क्र.", "mr-Latn": "Kr.", "hi-Latn": "No."},
    "litres": {"en": "Litres", "mr": "लिटर", "hi": "लीटर", "mr-Latn": "Litre", "hi-Latn": "Litre"},
    "amount": {"en": "Amount", "mr": "रक्कम", "hi": "रकम", "mr-Latn": "Rakkam", "hi-Latn": "Rakam"},
    "date": {"en": "Date", "mr": "तारीख", "hi": "तारीख", "mr-Latn": "Tarikh", "hi-Latn": "Date"},
    "slot": {"en": "Slot", "mr": "वेळ", "hi": "समय", "mr-Latn": "Vel", "hi-Latn": "Samay"},
    "type": {"en": "Type", "mr": "प्रकार", "hi": "प्रकार", "mr-Latn": "Prakar", "hi-Latn": "Type"},
    "fat": {"en": "FAT", "mr": "FAT", "hi": "FAT", "mr-Latn": "FAT", "hi-Latn": "FAT"},
    "snf": {"en": "SNF", "mr": "SNF", "hi": "SNF", "mr-Latn": "SNF", "hi-Latn": "SNF"},
    "rate": {"en": "Rate", "mr": "दर", "hi": "दर", "mr-Latn": "Dar", "hi-Latn": "Rate"},
    "qty": {"en": "Qty", "mr": "नग", "hi": "संख्या", "mr-Latn": "Nag", "hi-Latn": "Qty"},
    "item": {"en": "Item", "mr": "प्रकार", "hi": "प्रकार", "mr-Latn": "Prakar", "hi-Latn": "Item"},
    "balance": {"en": "Balance", "mr": "बाकी", "hi": "बकाया", "mr-Latn": "Baki", "hi-Latn": "Baki"},
    "payable": {"en": "Payable", "mr": "देय", "hi": "देय", "mr-Latn": "Dey", "hi-Latn": "Dey"},
    "entries": {"en": "Entries", "mr": "नोंदी", "hi": "एंट्री", "mr-Latn": "Nondi", "hi-Latn": "Entries"},
    "status": {"en": "Status", "mr": "स्थिती", "hi": "स्थिति", "mr-Latn": "Sthiti", "hi-Latn": "Status"},
}


def say(key, lang, **kw):
    entry = M[key]
    text = entry.get(lang) or entry.get(base_lang(lang)) or entry["en"]
    return text.format(**kw)


def col(key, lang):
    return COLUMNS[key].get(lang) or COLUMNS[key]["en"]


SUGGESTIONS = {
    "milk_total": [{"en": "And yesterday?", "mr": "आणि काल?", "hi": "और कल?", "mr-Latn": "Ani kal?", "hi-Latn": "Aur kal?"},
                   {"en": "Compare with yesterday", "mr": "कालशी तुलना", "hi": "कल से तुलना", "mr-Latn": "Kal shi tulna", "hi-Latn": "Kal se tulna"},
                   {"en": "Top customers today", "mr": "आज सर्वात जास्त दूध कोणाचे?", "hi": "आज सबसे ज़्यादा दूध किसका?", "mr-Latn": "Aaj sarvat jast dudh konache?", "hi-Latn": "Aaj sabse zyada doodh kiska?"}],
    "customer_milk": [{"en": "This month?", "mr": "या महिन्यात?", "hi": "इस महीने?", "mr-Latn": "Ya mahinyat?", "hi-Latn": "Is mahine?"},
                      {"en": "Their advance balance", "mr": "त्यांचा बाकी ॲडव्हान्स", "hi": "उनका बकाया एडवांस", "mr-Latn": "Tyancha baki advance", "hi-Latn": "Unka baki advance"}],
    "advances_given": [{"en": "Outstanding advances", "mr": "कोणाकोणाचा ॲडव्हान्स बाकी आहे?", "hi": "किसका एडवांस बाकी है?", "mr-Latn": "Kon kon cha advance baki ahe?", "hi-Latn": "Kiska advance baki hai?"}],
    "pending_entries": [{"en": "Evening pending entries", "mr": "संध्याकाळच्या बाकी नोंदी", "hi": "शाम की बाकी एंट्री", "mr-Latn": "Sandhyakalchya baki nondi", "hi-Latn": "Shaam ki baki entries"}],
    "app_help": [{"en": "How to generate a receipt?", "mr": "पावती कशी काढायची?", "hi": "रसीद कैसे निकालें?", "mr-Latn": "Pavti kashi kadhaychi?", "hi-Latn": "Receipt kaise nikalein?"}],
    "unknown": [{"en": "How much milk was collected today?", "mr": "आज एकूण दूध किती जमा झाले?", "hi": "आज कुल कितना दूध आया?", "mr-Latn": "Aaj ekun dudh kiti jama zala?", "hi-Latn": "Aaj total kitna doodh aaya?"},
                {"en": "Who got an advance today?", "mr": "आज कोणाकोणाचे advance भरले?", "hi": "आज किसे एडवांस दिया?", "mr-Latn": "Aaj konala advance dila?", "hi-Latn": "Aaj kise advance diya?"},
                {"en": "How do I add a new customer?", "mr": "नवीन ग्राहक कसा जोडायचा?", "hi": "नया ग्राहक कैसे जोड़ें?", "mr-Latn": "Navin grahak kasa jodaycha?", "hi-Latn": "Naya customer kaise add karein?"}],
}
SUGGESTIONS["greeting"] = SUGGESTIONS["unknown"]
SUGGESTIONS["capabilities"] = SUGGESTIONS["unknown"]


def suggestions(intent, lang):
    return [s.get(lang) or s["en"] for s in SUGGESTIONS.get(intent, [])][:3]


PERIOD_CHOICES = {
    "today": {"en": "Today", "mr": "आजचा", "hi": "आज का", "mr-Latn": "Aajcha", "hi-Latn": "Aaj ka"},
    "this_month": {"en": "This month", "mr": "या महिन्याचा", "hi": "इस महीने का",
                   "mr-Latn": "Ya mahinyacha", "hi-Latn": "Is mahine ka"},
    "last_month": {"en": "Last month", "mr": "मागील महिन्याचा", "hi": "पिछले महीने का",
                   "mr-Latn": "Magil mahinyacha", "hi-Latn": "Pichhle mahine ka"},
}

INTENT_TITLES = {
    "advances_given": {"en": "advances given", "mr": "दिलेले ॲडव्हान्स", "hi": "दिए गए एडवांस",
                       "mr-Latn": "dilele advance", "hi-Latn": "diye gaye advance"},
    "advance_deductions": {"en": "advance deductions", "mr": "ॲडव्हान्स कपात", "hi": "एडवांस कटौती",
                           "mr-Latn": "advance kapat", "hi-Latn": "advance katauti"},
    "advance_outstanding": {"en": "outstanding advances", "mr": "बाकी ॲडव्हान्स", "hi": "बकाया एडवांस",
                            "mr-Latn": "baki advance", "hi-Latn": "baki advance"},
    "customer_advance": {"en": "advance balance", "mr": "ॲडव्हान्स शिल्लक", "hi": "एडवांस बकाया",
                         "mr-Latn": "advance shillak", "hi-Latn": "advance baki"},
    "payment_summary": {"en": "payment summary", "mr": "पेमेंट / हिशोब", "hi": "भुगतान / हिसाब",
                        "mr-Latn": "payment / hishob", "hi-Latn": "payment / hisab"},
    "customer_balance": {"en": "customer account (payable)", "mr": "ग्राहकाचा हिशोब (देय रक्कम)",
                         "hi": "ग्राहक का हिसाब (देय रकम)", "mr-Latn": "grahakacha hishob (dey rakkam)",
                         "hi-Latn": "customer ka hisab (dey rakam)"},
    "milk_rates": {"en": "milk rates", "mr": "दूध दर", "hi": "दूध दर", "mr-Latn": "dudh dar",
                   "hi-Latn": "milk rate"},
    "staff_info": {"en": "staff details", "mr": "स्टाफ माहिती", "hi": "स्टाफ जानकारी",
                   "mr-Latn": "staff mahiti", "hi-Latn": "staff jankari"},
}


def choice_label(table, key, lang):
    entry = table[key]
    return entry.get(lang) or entry.get(base_lang(lang)) or entry["en"]
