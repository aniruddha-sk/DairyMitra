# DairyPro AI Assistant — knowledge base

## Contents (29 articles, `assistant/knowledge/`)

| File | Articles |
|---|---|
| `customers.md` | add customer · view/search/edit/delete customers · customer portal |
| `milk.md` | litre-rate milk entry · correcting entries · reports (milk summary, customer report, Reports) · dashboard |
| `rates.md` | milk rate · customer-wise rate · wrong / zero rate troubleshooting · food sack rates |
| `fat_snf.md` | FAT/SNF mode · rate charts · FAT/SNF entry and finalising · "rate not found" · FAT/SNF receipts/summary |
| `money.md` | advances (give / deduct / edit) · how deductions affect payment and balance · food sack entry · calculation & payment pages, bank report · receipts |
| `account.md` | offline use · sync problems · login, OTP, password · staff · settings & language · subscription · backup, install, analysis pages · what the assistant can and cannot do |

Every statement was checked against the code and templates (menu labels are the
real `_()` labels, e.g. *Milk collection*, *Food sack*, *Edit entries*, *Final
submit (save all)*). Features that do not exist are stated as such (e.g. no
customer active/inactive status).

## Format

```markdown
---
id: add_customer                       # unique
title_en: How to add a new customer
title_mr: नवीन ग्राहक कसा जोडायचा
title_hi: नया ग्राहक कैसे जोड़ें
roles: owner                           # owner and/or staff who may see it
keywords: add new customer navin grahak jodne naya customer ...   # how people ask
---
@en
English answer
@mr
Marathi answer
@hi
Hindi answer
```

Several articles may share one file. All three languages are required
(`tests/test_assistant_nlu.py` fails otherwise).

## Retrieval (RAG)

* One chunk per article (an article is one task, so it is the meaningful unit).
* Two vectors per chunk: titles + keywords (weight 0.65) and the three bodies
  (0.35), both TF-IDF character 2–5-grams of the transliterated, phonetically
  folded text — so `pavti kashi kadhaychi`, `पावती कशी काढायची` and `how to print
  receipts` reach the same article. Question words ("how to", "kasa", "kaise")
  are removed before comparing.
* Score threshold 0.20 (0.30 when the question was not recognised as a help
  question). Below it the assistant says it cannot find the answer instead of
  guessing; articles not allowed for the user's role are filtered out.
* Without a model the reply is the article text in the user's language
  (Roman Marathi/Hindi users get the Devanagari text). With a model the top 1–2
  articles are rewritten in the user's language/script under the rule "use only
  this text"; an answer containing a number not present in the articles is
  discarded. The article id is returned in `sources`.
* Optional dense embeddings: `python -m assistant.kb build --embed` stores
  embeddings (Gemini / OpenAI) in `knowledge/embeddings.json`; at query time they
  are blended 40 % with the local score.

## Updating

1. Edit or add a `.md` file.
2. `python -m assistant.kb build` (writes `knowledge/index.json`; at start-up a
   stale index is rebuilt in memory automatically, so a forgotten build never
   serves old text). `python -m assistant.kb check` exits 1 when stale (CI).
3. `python -m assistant.kb search "your question"` shows the ranking.
4. `pytest tests/test_assistant_nlu.py` (structure, index, retrieval tests).

No model retraining is ever needed.
