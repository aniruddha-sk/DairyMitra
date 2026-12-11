"""
Conversation context for follow-up questions.

Stored in the user's own signed Flask session (never shared between users),
bound to the tenant and the actor (owner / staff id) that created it, and
expired after CONTEXT_TTL seconds of inactivity. It holds only what a
follow-up needs: the last few parsed questions (intent, dates, customer id,
filters) and a pending clarification. No names, amounts or records are
stored, and it is cleared on logout (session.clear) and by "Clear chat".
"""
import time

from .dates import DateSpec

SESSION_KEY = "dp_ai_ctx"
CONTEXT_TTL = 30 * 60
MAX_TURNS = 3


class ConversationState:
    def __init__(self, tenant, actor):
        self.tenant = tenant
        self.actor = actor
        self.turns = []          # newest last: dict(intent, dates, vendor_id, session, animal, metric)
        self.pending = None      # dict(kind, options, query)
        self.updated = time.time()

    # ------------------------------------------------------------ storage
    @classmethod
    def load(cls, store, ctx, now=None):
        now = now or time.time()
        raw = store.get(SESSION_KEY) if store is not None else None
        state = cls(ctx.user_id, ctx.actor)
        if not isinstance(raw, dict):
            return state
        if raw.get("t") != ctx.user_id or raw.get("a") != ctx.actor:
            return state                     # another login: never reuse
        if now - float(raw.get("u") or 0) > CONTEXT_TTL:
            return state
        state.turns = [t for t in raw.get("turns", []) if isinstance(t, dict)][-MAX_TURNS:]
        state.pending = raw.get("p") if isinstance(raw.get("p"), dict) else None
        state.updated = float(raw.get("u"))
        return state

    def save(self, store):
        if store is None:
            return
        store[SESSION_KEY] = {"t": self.tenant, "a": self.actor, "u": time.time(),
                              "turns": self.turns[-MAX_TURNS:], "p": self.pending}

    @staticmethod
    def clear(store):
        if store is not None:
            store.pop(SESSION_KEY, None)

    # ------------------------------------------------------------- turns
    @property
    def last(self):
        return self.turns[-1] if self.turns else None

    def remember(self, pq):
        self.turns.append({
            "intent": pq.intent,
            "dates": [d.as_dict() for d in pq.dates[:2]],
            "vendor_id": pq.vendor_id,
            "session": pq.session, "animal": pq.animal, "metric": pq.metric,
        })
        self.turns = self.turns[-MAX_TURNS:]

    @staticmethod
    def dates_of(turn):
        return [DateSpec.from_dict(d) for d in (turn or {}).get("dates", [])]
