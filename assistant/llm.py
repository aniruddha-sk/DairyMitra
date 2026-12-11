"""
Optional language-model providers.

The assistant works WITHOUT any model: understanding, data answers and
knowledge-base answers are local. A configured model is used for two
narrow jobs only:

1. understanding fallback — when the local layers cannot classify a
   question, the model returns JSON {intent, customer_name, dates, ...}
   which is validated against the same schema as the local parser;
2. phrasing knowledge-base answers — the model rewrites the retrieved
   DairyPro guide text in the user's language/script, using that text
   only.

The model never receives tenant data (no names, numbers or records), never
writes SQL and never chooses the dairy: every data answer is produced from
validated tool results by templates.

Configuration (environment)
  ASSISTANT_LLM_PROVIDER  auto (default) | gemini | openai | local | none
  GEMINI_API_KEY, GEMINI_MODEL, GEMINI_EMBED_MODEL
  OPENAI_API_KEY, OPENAI_MODEL, OPENAI_EMBED_MODEL, OPENAI_BASE_URL
  ASSISTANT_LLM_BASE_URL, ASSISTANT_LLM_MODEL, ASSISTANT_LLM_API_KEY
      (local / self-hosted OpenAI-compatible server, e.g. Ollama or vLLM)
  ASSISTANT_LLM_TIMEOUT   seconds (default 8)
"""
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request

log = logging.getLogger("dairypro.assistant.llm")

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"        # the model the app already used
DEFAULT_GEMINI_EMBED = "gemini-embedding-001"


class ProviderError(Exception):
    pass


class Provider:
    name = "none"
    model = None
    embed_model = None

    def __init__(self):
        self._lock = threading.Lock()
        self._failures = 0
        self._open_until = 0.0

    # circuit breaker: three failures in a row pause the provider for 60 s,
    # so a provider outage never slows every question down
    def available(self):
        return self.configured() and time.monotonic() >= self._open_until

    def configured(self):
        return False

    def _ok(self):
        with self._lock:
            self._failures = 0

    def _fail(self):
        with self._lock:
            self._failures += 1
            if self._failures >= 3:
                self._open_until = time.monotonic() + 60
                self._failures = 0

    def can_embed(self):
        return False

    def generate_json(self, system, prompt, schema=None):
        raise ProviderError("no provider")

    def generate_text(self, system, prompt):
        raise ProviderError("no provider")

    def embed(self, texts):
        raise ProviderError("no provider")

    def call(self, fn, *args):
        if not self.available():
            raise ProviderError("provider unavailable")
        try:
            result = fn(*args)
        except Exception as e:      # network, quota, parsing ...
            self._fail()
            log.warning("LLM provider %s failed: %s", self.name, type(e).__name__)
            raise ProviderError(str(type(e).__name__)) from e
        self._ok()
        return result

    def health(self):
        return {"provider": self.name, "configured": self.configured(),
                "available": self.available(), "model": self.model}


class NullProvider(Provider):
    pass


def _timeout():
    try:
        return max(1.0, min(float(os.getenv("ASSISTANT_LLM_TIMEOUT", "8")), 30.0))
    except ValueError:
        return 8.0


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, api_key, model=None, embed_model=None):
        super().__init__()
        self.api_key = api_key
        self.model = model or DEFAULT_GEMINI_MODEL
        self.embed_model = embed_model or DEFAULT_GEMINI_EMBED
        self._client = None

    def configured(self):
        return bool(self.api_key)

    def can_embed(self):
        return self.configured()

    def _get(self):
        # created lazily per worker process (never shared across a fork)
        if self._client is None:
            from google import genai
            from google.genai import types
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=int(_timeout() * 1000)))
        return self._client

    def _json(self, system, prompt, schema):
        from google.genai import types
        cfg = types.GenerateContentConfig(system_instruction=system, temperature=0.0,
                                          response_mime_type="application/json",
                                          max_output_tokens=400)
        resp = self._get().models.generate_content(model=self.model, contents=prompt, config=cfg)
        return json.loads(resp.text or "{}")

    def _text(self, system, prompt):
        from google.genai import types
        cfg = types.GenerateContentConfig(system_instruction=system, temperature=0.2,
                                          max_output_tokens=600)
        resp = self._get().models.generate_content(model=self.model, contents=prompt, config=cfg)
        return (resp.text or "").strip()

    def _embed(self, texts):
        resp = self._get().models.embed_content(model=self.embed_model, contents=list(texts))
        return [list(e.values) for e in resp.embeddings]

    def generate_json(self, system, prompt, schema=None):
        return self.call(self._json, system, prompt, schema)

    def generate_text(self, system, prompt):
        return self.call(self._text, system, prompt)

    def embed(self, texts):
        return self.call(self._embed, texts)


class OpenAICompatibleProvider(Provider):
    """OpenAI, or any server with the OpenAI /v1 API (Ollama, vLLM, ...)."""

    def __init__(self, name, base_url, api_key, model, embed_model=None):
        super().__init__()
        self.name = name
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.api_key = api_key
        self.model = model
        self.embed_model = embed_model

    def configured(self):
        return bool(self.model and (self.api_key or self.name == "local"))

    def can_embed(self):
        return self.configured() and bool(self.embed_model)

    def _post(self, path, body):
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        req = urllib.request.Request(self.base_url + path, data=json.dumps(body).encode(),
                                     headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=_timeout()) as r:   # noqa: S310 (configured URL)
            return json.loads(r.read().decode("utf-8"))

    def _chat(self, system, prompt, json_mode):
        body = {"model": self.model, "temperature": 0.0 if json_mode else 0.2,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": prompt}], "max_tokens": 600}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        data = self._post("/chat/completions", body)
        return data["choices"][0]["message"]["content"] or ""

    def generate_json(self, system, prompt, schema=None):
        return self.call(lambda: json.loads(self._chat(system, prompt, True) or "{}"))

    def generate_text(self, system, prompt):
        return self.call(lambda: self._chat(system, prompt, False).strip())

    def embed(self, texts):
        return self.call(lambda: [d["embedding"] for d in self._post(
            "/embeddings", {"model": self.embed_model, "input": list(texts)})["data"]])


_provider = None
_plock = threading.Lock()


def build_provider(env=None):
    env = os.environ if env is None else env
    choice = (env.get("ASSISTANT_LLM_PROVIDER") or "auto").strip().lower()
    gemini_key = env.get("GEMINI_API_KEY")
    openai_key = env.get("OPENAI_API_KEY")
    if choice == "none":
        return NullProvider()
    if choice == "gemini" or (choice == "auto" and gemini_key):
        return GeminiProvider(gemini_key, env.get("GEMINI_MODEL"), env.get("GEMINI_EMBED_MODEL"))
    if choice == "openai" or (choice == "auto" and openai_key):
        return OpenAICompatibleProvider("openai", env.get("OPENAI_BASE_URL"), openai_key,
                                        env.get("OPENAI_MODEL"), env.get("OPENAI_EMBED_MODEL"))
    if choice == "local" or (choice == "auto" and env.get("ASSISTANT_LLM_BASE_URL")):
        return OpenAICompatibleProvider("local", env.get("ASSISTANT_LLM_BASE_URL"),
                                        env.get("ASSISTANT_LLM_API_KEY"),
                                        env.get("ASSISTANT_LLM_MODEL"),
                                        env.get("ASSISTANT_LLM_EMBED_MODEL"))
    return NullProvider()


def get_provider():
    global _provider
    if _provider is None:
        with _plock:
            if _provider is None:
                _provider = build_provider()
    return _provider


def set_provider(provider):
    """Tests and the app factory may inject a provider."""
    global _provider
    _provider = provider
