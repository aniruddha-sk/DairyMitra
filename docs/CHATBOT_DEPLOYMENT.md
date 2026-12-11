# DairyPro AI Assistant — deployment

## Steps (Railway, same pipeline as the rest of DairyPro)

1. Back up the database (`mysqldump --single-transaction …`).
2. Deploy the code. The pre-deploy command `python -m migrations` applies
   **004** (`ai_question_log`, additive; nothing else changes).
3. Optional variables (Service → Variables): `ASSISTANT_LLM_PROVIDER`,
   `GEMINI_API_KEY` (already present on existing deployments), `ASSISTANT_LLM_TIMEOUT`,
   `ASSISTANT_LOG_QUESTIONS`, `ASSISTANT_LOG_RETENTION_DAYS`. Without any key the
   assistant still answers data and help questions.
4. Check:
   * `GET /healthcheck?deep=1` → `"migrations":"up_to_date"`
   * as a platform administrator: `GET /api/chat/health` →
     `{"knowledge_articles": 29, "provider": {...}}`
   * log in as an owner, open the bot, ask "आज एकूण दूध किती जमा झाले?" and
     compare with the dashboard.
5. Static files: `DP_ASSET_VERSION` (app.py) and the service worker `VERSION`
   were bumped (2026.11.28), so browsers fetch the new `dp-ai.js` / `dp-ai.css`.

## Rollback

Redeploy the previous release. Table `ai_question_log` can stay (unused by the
old code) or be dropped: `DROP TABLE ai_question_log;` and
`DELETE FROM schema_migrations WHERE version='004';`.

## Production behaviour

* **Load**: no model call for normal questions; a question costs a few indexed
  SELECTs (median NLU ≈ 3 ms). The knowledge index and the classifier are built
  once per worker (lazy, < 1 s). gunicorn settings are unchanged.
* **Timeouts / retries**: model calls time out after `ASSISTANT_LLM_TIMEOUT`;
  three failures pause the provider for 60 s (circuit breaker); the answer then
  comes from the local layers. No automatic retries (a retry button is shown to
  the user for network/server errors).
* **Database**: the request's existing connection is used inside a READ ONLY
  transaction followed by ROLLBACK; no extra connections or pools.
* **Logging**: `dairypro.assistant` logger (warnings for provider failures,
  exceptions with stack traces but without user text). `dm_audit_log` gets
  `assistant_question` with intent/outcome/language. Quality monitoring:
  `SELECT intent, outcome, COUNT(*), AVG(latency_ms), SUM(feedback=-1) FROM
  ai_question_log GROUP BY intent, outcome;`
* **Caching**: none across requests (answers are tenant-specific and must be
  current); per-request caches only.
* **Retention**: ~2 % of logged questions trigger a purge of rows older than the
  retention period (max 1000 rows per purge).

## Optional: read-only database user

Not required (the READ ONLY transaction already makes MySQL reject writes). If a
separate account is preferred for defence in depth, create a user with
`GRANT SELECT ON dairypro.* TO 'dairypro_ai'@'%'` and point a dedicated
connection at it in `AssistantBackend.cursor()`; this changes no other code.
