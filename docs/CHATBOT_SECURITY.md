# DairyPro AI Assistant — security

## 1. Tenant isolation

* The tenant is `session["id"]` (signed Flask session, set at login). The route
  builds `TenantContext(user_id, role, staff_id)` from the session only; extra
  fields in the request body (`user_id`, `tenant_id`, …) are ignored — tested.
* Every tool query has `WHERE user_id = %s` (staff: `owner_id`), joins repeat
  the tenant condition (`food_sack_rates.user_id = food_sack.user_id`, vendor
  joins on `(vendor_id, user_id)`).
* Customer names and numbers are resolved only against the tenant's own
  directory; a customer choice after "which customer?" must be one of the
  options the server offered in this session.
* Conversation context is stored in the user's own session, bound to tenant +
  actor and expires after 30 minutes; another login never reuses it (tested).
* Language models never receive tenant data or the tenant id.

Tests: `TestSecurity` in `tests/test_assistant.py` (other dairy's customer by
name and number, same customer numbers in two dairies, body-supplied tenant,
context after switching login).

## 2. Read-only enforcement (three layers)

1. No tool contains INSERT/UPDATE/DELETE; write requests are answered with
   "I can explain how … but I cannot modify your records through the chatbot".
2. `ReadOnlyCursor` rejects every statement that is not a single SELECT/WITH.
3. `START TRANSACTION READ ONLY` … `ROLLBACK` around the whole question on the
   request's connection: MySQL itself rejects writes (error 1792), including
   from reused application helpers. Tested by attempting an UPDATE inside it.

Writes the feature does make: one `ai_question_log` row per question, the
optional feedback flag on that row, `dm_audit_log`/rate-limit rows written by the
existing helpers — all outside the read-only transaction, none in business tables.

Optional extra hardening: a separate MySQL user with only SELECT on business
tables is not required because of layer 3; if you prefer it, see CHATBOT_DEPLOYMENT.md.

## 3. Input handling and prompt injection

* JSON body only; `message` must be a string ≤ 1000 characters; `choice` a
  positive integer ≤ 9 digits; empty messages rejected (400).
* CSRF: the route is protected by Flask-WTF like every POST (the page's
  `csrf.js` adds `X-CSRFToken`); tested with CSRF enabled.
* Rate limits: 40 questions / 10 min per user, 120 per IP, 60 feedback / 10 min.
* User text is never executed and never becomes SQL. Attempts to override
  instructions, reveal prompts/keys/passwords, reach other dairies, or SQL
  fragments are detected (lexicon + regex) and refused without numbers.
* When a model is used, the question is wrapped in `<question>` tags with the
  instruction to treat it as data; its JSON output is validated against fixed
  enums/date rules; help answers containing numbers not present in the retrieved
  guide text are discarded.
* Knowledge-base files are written by the maintainers (trusted) but are still
  only shown as text.

## 4. Output and privacy

* Answers are rendered with `textContent` in the browser (no HTML injection).
* Money (amounts, payments, advances, balances, rates) only for the owner —
  same rule as the pages; staff get litres and counts.
* Bank account numbers and IFSC codes are never shown; phone and address only
  to the owner.
* Error replies never contain exception text, SQL, prompts or keys
  (`/api/chat/health` is admin-only and reports provider name/model only).
* `ai_question_log` stores intent, language, outcome, latency and feedback; the
  question text only with `ASSISTANT_LOG_QUESTIONS=1` (digits masked, 300
  chars). Rows are deleted with the dairy (FK CASCADE) and purged after
  `ASSISTANT_LOG_RETENTION_DAYS` (default 30).
* The chat transcript in the browser lives in `sessionStorage` for that tab,
  keyed by dairy + user, and is cleared on logout and by "Clear chat".

## 5. Secrets

API keys only from environment variables (`GEMINI_API_KEY`, `OPENAI_API_KEY`,
`ASSISTANT_LLM_API_KEY`); none in code, templates or JavaScript.

## 6. Limitations

* Detection of malicious phrasing is pattern based; a cleverly worded request
  may get a help answer instead of a refusal. It can still only read the
  logged-in dairy's data, because isolation does not depend on detection.
* No external penetration test was performed.
