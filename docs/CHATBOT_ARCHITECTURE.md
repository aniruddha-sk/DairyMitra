# DairyPro AI Assistant — architecture

The assistant answers DairyPro questions in Marathi, Hindi and English (Devanagari
or Roman script, Hinglish, typing mistakes). It reads the logged-in dairy's own
records and the DairyPro guide. It is **read-only**: it never adds, changes or
deletes anything.

## 1. What existed before (audit, 28 Nov 2026)

| Item | Finding | Decision |
|---|---|---|
| `POST /api/chat` in `app.py` | Gemini function calling with 10 Python tools; needed `GEMINI_API_KEY`, otherwise HTTP 500 | Same URL, endpoint name (`dairy_mitr_ai_chat`) and `reply`/`response` fields kept; body replaced |
| Milk tools | read only `milk_collection` (litre-rate); FAT/SNF dairies (`fat_snf_milk_collection`) got wrong totals | Tools read **both** systems |
| Customer lookup | SQL `LIKE '%name%'`; Roman vs Devanagari names never matched | Phonetic fuzzy matching against the dairy's own list, with ambiguity questions |
| Context | none (every question was new) | Follow-up context in the session |
| Prompt / tools | money tools already owner-only | Kept (staff never see money) |
| UI | `static/js/dp-ai.js`, `static/css/dp-ai.css`, markup in `templates/base.html` | Upgraded in place (same element ids) |
| Tables | none for the chatbot | One log table (migration 004) |

Removed: the old system prompt and the ten `get_*` tool functions (only the old
route used them; the new tools cover all of them and fix the FAT/SNF omission),
and the top-level `google.genai` import (now loaded lazily by the provider).

## 2. Request flow

```
browser (dp-ai.js) ──POST /api/chat {message[, choice]}──▶ app.py: dairy_mitr_ai_chat
   CSRF (Flask-WTF) · login + role (session) · staff allow-list · subscription
   input validation (str, ≤1000 chars) · rate limit (40/10 min per user, 120 per IP)
   TenantContext(user_id=session["id"], role, staff_id)   ← never from the body
        │
        ▼
assistant.engine.Assistant.handle()
   ┌ START TRANSACTION READ ONLY (request's MySQL connection) ─────────────────┐
   │ 1 directory  = this dairy's customers (SELECT … WHERE user_id = tenant)  │
   │ 2 nlu        = normalise → lexicon → names → dates/entities → rules      │
   │ 3 context    = pending clarification / follow-up from the session        │
   │ 4 semantic   = k-NN on char n-grams (if rules are not decisive)          │
   │ 5 LLM        = optional JSON understanding (validated), question only    │
   │ 6 validate   = customer resolved? dates? role allowed?                   │
   │ 7 tools      = DataTools (ReadOnlyCursor, parameterised, LIMITed)        │
   │ 8 render     = i18n templates from tool results (no invented numbers)    │
   └ ROLLBACK ────────────────────────────────────────────────────────────────┘
        │
        ▼
   ai_question_log row (intent, language, outcome, latency; no answer, no data)
   JSON {success, answer, reply, response, intent, language, confidence, outcome,
         data, table, options, suggestions, sources, log_id}
```

## 3. Package layout (`assistant/`)

| Module | Responsibility |
|---|---|
| `normalize.py` | NFC, Devanagari digits, Devanagari→Roman transliteration with schwa deletion, phonetic keys (aa/a, z/j, sh/s, aspirates, doubles), OSA edit distance |
| `lexicon.py` | ~60 concepts × Marathi/Hindi/English variants (Devanagari + Roman + misspellings); exact → suffix-stripped → fuzzy matching; joined-word splitting |
| `names.py` | Customer resolution: customer numbers (`customer 12`, `ग्राहक क्र. 12`, `#12`), phonetic fuzzy names, possessive suffixes, ambiguity detection |
| `dates.py` | today/yesterday/parva, N days ago, weekdays, this/last week/month/year, last N days, numeric dates, month names (3 languages), ranges |
| `nlu.py` | Language detection, entity extraction, intent rules → validated `ParsedQuery`; name-slot protection for unknown names |
| `semantic.py` | k-NN intent classifier (TF-IDF char 2–4-grams of phonetic text + lexicon concepts) over `data/questions.jsonl` (train split) |
| `pipeline.py` | Combines rules and semantic decisions |
| `context.py` | Conversation state in the signed session: last 3 turns, pending clarification, tenant/actor bound, 30 min TTL |
| `tools.py` | `TenantContext`, `ReadOnlyCursor`, `DataTools` (see CHATBOT_DATABASE_TOOLS.md) |
| `kb.py` + `knowledge/*.md` | Knowledge base, index build/check/search CLI, retrieval |
| `llm.py` | Provider abstraction: Gemini, OpenAI, local OpenAI-compatible, none; timeout + circuit breaker |
| `i18n.py` | Reply templates in en / mr / hi / mr-Latn / hi-Latn, Indian number format, DD/MM/YYYY |
| `engine.py` | Orchestration, follow-ups, clarifications, permissions, renderers |
| `evaluate.py`, `data/` | Labelled dataset, holdout set, evaluation report |

`app.py` adds only `AssistantBackend` (adapter to the app's own functions:
`db_cursor`, `get_vendor_rate`, `build_statements`, `resolve_fsn_rate`,
`find_rate`, `get_mode`, `subscription_state`) and four routes.

## 4. Why this design (model choice)

* **Local first.** Every data answer is produced locally: understanding,
  SQL (fixed, parameterised), numbers and wording. This works with no API key,
  costs nothing per question (~3 ms median), and no dairy data leaves the server.
* **No free-text SQL, no model-written answers for data.** A model can read
  Marathi well but can also misread a number; templated answers from tool results
  cannot fabricate one.
* **The optional model is narrow.** Gemini (already used by the app; good
  Marathi/Hindi/Hinglish understanding and JSON output) or any OpenAI-compatible
  model is asked only (a) to classify a question the local layers could not, as
  JSON that is validated against the same schema, and (b) to phrase a help answer
  from retrieved guide text, with a check that every number in its answer appears
  in the guide. It never receives customer names, records or the tenant.
* **No fine-tuning.** The evaluation (CHATBOT_TESTING.md) shows the local stack
  at 95 % intent accuracy on an untuned holdout; fine-tuning a model was not
  justified by the measurements. Real question logs (opt-in) are the next data source.
* **Vector store.** 29 articles do not justify FAISS or pgvector: a TF-IDF
  character n-gram index over phonetic text is built in milliseconds at start-up,
  matches Roman and Devanagari queries, and has no extra infrastructure. Dense
  embeddings can be blended in (`python -m assistant.kb build --embed`).

## 5. Reply status

`SUCCESS` (data found) · `NO_DATA` (query ran, nothing matched — the answer
names the last date with data) · `QUERY_ERROR` (database failure, logged with a
stack trace, user sees a neutral message) · `CLARIFICATION_REQUIRED` (customer,
period or confirmation needed; options are returned and only server-offered
choices are accepted) · `INVALID_QUERY` (not understood, security refusal,
change request) · `NOT_PERMITTED` (money asked by staff).

Feature coverage per module and the root-cause analysis of the second
iteration: [CHATBOT_FEATURE_INVENTORY.md](CHATBOT_FEATURE_INVENTORY.md).

## 6. Known limitations

See CHATBOT_TESTING.md §5 and CHATBOT_SECURITY.md §6.
