# DairyPro AI Assistant — testing and evaluation

All numbers below were produced on 28 Nov 2026 in this repository (Windows,
Python 3.14 locally; production runs 3.11 and every new file parses with the
3.11 grammar). Nothing here is claimed beyond what was run.

## 1. How to run

```bash
# server tests (DISPOSABLE MySQL 8 — database dairymitr_pytest is dropped)
TEST_MYSQL_HOST=127.0.0.1 TEST_MYSQL_USER=root TEST_MYSQL_PASSWORD=... pytest tests
pytest tests/test_assistant_nlu.py          # no database needed
python -m assistant.evaluate                # test split report
python -m assistant.evaluate --split holdout --errors 20
```

## 2. Automated tests (second iteration, 30 Nov 2026)

| Suite | Result |
|---|---|
| `tests/test_assistant.py` (MySQL, through `POST /api/chat`) | **142 passed** |
| `tests/test_assistant_nlu.py` (no DB) | **90 passed** |
| Whole suite `pytest tests` | **554 passed, 3 failed** — the same 3 tests fail on the unchanged code (baseline 322 passed / 3 failed): they read the developer's local `.env` (SECRET_KEY, Razorpay keys, `DAIRYPRO_ADMIN_EMAILS`) and are not related to the assistant |
| Browser check (Chrome via Playwright, desktop 1280 px + phone 390 px) | **22/22**: suggestion chips, data answer, "which customer?" buttons, "which period?" buttons → statement, tables, no HTML injection, history across pages, clear chat, full-screen phone layout, no JavaScript errors |
| `tools/check_inline_js.py` | 0 syntax errors |
| `tools/i18n_extract.py --report` | incomplete: 0 |

Areas covered: all language forms incl. the requirement's exact examples
("aaj kiti dudh jama zale", "aajcha dudh?", "aaj kiti dud jam zal", "kal sakali
ramesh ne kiti dudh dile", "october madhe … payments zalyat", "Ramesh cha
hishob sang" → "ya mahinyacha", "kalcha?", "buffalo cha sang"), spelling
mistakes, customer name variations, dates, slots, milk types, pending entries,
advances, food sacks, FAT/SNF, payments/statements (hand-computed figures),
follow-ups, clarifications (customer, period, confirmation), status codes
(`SUCCESS`, `NO_DATA` with last collection date, `QUERY_ERROR` on database
failure, `CLARIFICATION_REQUIRED`, `INVALID_QUERY`, `NOT_PERMITTED`), invalid
requests, provider failures and validation, tenant isolation, read-only
enforcement, prompt injection, logging privacy.

## 3. Understanding accuracy

Dataset `assistant/data/questions.jsonl` (version in `questions.meta.json`):
1,088 questions — 366 hand-written, 722 generated variants (typing mistakes,
joined words, Devanagari spelling variants); English 396, Roman Marathi 371,
Roman Hindi 172, Marathi 80, mixed 42, Hindi 27. Split by **phonetic key**
(train 720 / validation 116 / test 252) so a question and its spelling twins
never sit in different splits; exact phonetic duplicates are removed and
conflicting labels make the build fail. Holdout: 120 questions written after
the first rules freeze, never used for tuning.

Rules for tuning: the validation split only. Test and holdout are report-only.
(In the first iteration the test split had been inspected; its 96.3 % figure
also counted trivial duplicates. The figures below replace it.)

| Set | n | Rules only | Similarity only | **Combined** |
|---|---|---|---|---|
| Validation (used for tuning) | 116 | 94.0 % | 64.7 % | **94.8 %** |
| Test (report only; mostly generated typos) | 252 | 90.5 % | 60.7 % | **90.5 %** |
| **Holdout** (never tuned on) | 120 | 95.8 % | 74.2 % | **95.8 %** |

Holdout by language: Marathi 100 %, Roman Marathi 100 %, Hindi 100 %, mixed
100 %, Roman Hindi 94.1 %, English 90.9 %. Holdout entities: date, customer,
slot, milk type, metric, FAT/SNF values all 100 %. Test-split entities: date
92.9 %, customer 92.5 %, others 100 %. Per-intent precision/recall/F1:
`python -m assistant.evaluate --split test` (`per_intent`). Latency of the
understanding step: median ≈ 3 ms, p95 < 8 ms.

The remaining errors are mainly typing mistakes in the first letters of a
word, words typed together with a name ("Kalemilk"), and English phrasings
such as "is today more than yesterday".

## 4. Retrieval quality

Knowledge-base top-1: 15/15 in the automated tests (9 through the API, 6
unit) and 24/24 in manual `python -m assistant.kb search` checks during
development, across all language forms; off-topic questions ("tell me
a joke about cricket", "who won the cricket match") stay below the threshold and
get "I could not find this in the DairyPro guide".

## 5. Known limitations

* The evaluation questions were written by the same author as the lexicon;
  real users will phrase things differently. Enable `ASSISTANT_LOG_QUESTIONS=1`
  for a while (with the dairies' consent) and add failing questions to the
  dataset; the `fallback` outcome and 👎 feedback in `ai_question_log` show where.
* Typing mistakes in the **first letters** of a word are deliberately tolerated
  less (so that an unknown name like "Mahesh" is not read as म्हैस); such
  questions may get "not understood".
* English phrasing is the weakest language on the holdout (88.6 %).
* Hindi "kal" is always read as yesterday.
* Help answers without a model are the article text in Devanagari for Roman
  Marathi/Hindi users.
* The model fallback (Gemini/OpenAI/local) was tested with fake providers only;
  no paid API call was made during testing.
* No load test was run specifically for the assistant.
