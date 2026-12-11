# DairyPro AI Assistant — setup

## Requirements

Nothing new to install: the assistant uses packages already in
`requirements.txt` (`scikit-learn` + its `scipy`/`numpy`, and `google-genai`
only if Gemini is used). Python 3.11 (as `runtime.txt`), MySQL 8.

## Local

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m migrations                 # applies 004 (ai_question_log) — re-runnable
python -m assistant.kb build         # knowledge index (optional: auto-rebuilt if stale)
python app.py                        # log in as owner or staff → green bot button
```

The assistant works with **no API key**. To add a model, set ONE of:

| Provider | Variables |
|---|---|
| Gemini (existing) | `GEMINI_API_KEY`, optional `GEMINI_MODEL` (default `gemini-3.8-flash`), `GEMINI_EMBED_MODEL` |
| OpenAI | `OPENAI_API_KEY`, `OPENAI_MODEL` (required), optional `OPENAI_EMBED_MODEL`, `OPENAI_BASE_URL` |
| Self-hosted (Ollama, vLLM, llama.cpp server) | `ASSISTANT_LLM_PROVIDER=local`, `ASSISTANT_LLM_BASE_URL=http://host:port/v1`, `ASSISTANT_LLM_MODEL` |
| None | `ASSISTANT_LLM_PROVIDER=none` |

`ASSISTANT_LLM_PROVIDER=auto` (default) picks the first configured. Other
variables: `ASSISTANT_LLM_TIMEOUT` (seconds, default 8), `ASSISTANT_LOG_QUESTIONS`
(0/1), `ASSISTANT_LOG_RETENTION_DAYS` (30). All are listed in `.env.example`.

Choosing a self-hosted model: it must read Marathi/Hindi in both scripts and
return JSON reliably; check its licence for commercial use. It is only used for
unusual phrasings and for wording help answers, so a small instruction model is
enough; run `python -m assistant.evaluate --split holdout` before and after.

## Commands

```bash
python -m assistant.evaluate                    # accuracy on the test split
python -m assistant.evaluate --split holdout    # accuracy on untuned questions
python -m assistant.evaluate --errors 30        # show mistakes
python -m assistant.evaluate --split validation # tune against this split only
python -m assistant.data.build_dataset          # rebuild after editing examples: questions.jsonl
                                                # (train/validation/test by phonetic key, near-duplicates
                                                # removed, label conflicts rejected), questions_holdout.jsonl,
                                                # questions.meta.json (version + counts), intents.json (registry)
python -m assistant.kb build | check | search "pavti kashi"
```

## Adding a question type

1. Add the words to `assistant/lexicon.py` (concept variants, all scripts).
2. Add a rule in `nlu._classify` and an entry in `nlu.INTENTS`.
3. Add a read-only tool in `tools.py` (tenant filter, parameters, LIMIT).
4. Add a renderer `_r_<intent>` in `engine.py` and the texts in `i18n.M`
   (all five language forms; a test checks placeholders match).
5. Add examples to `data/build_dataset.py`, rebuild, run the evaluation and
   `pytest tests/test_assistant*.py`.
