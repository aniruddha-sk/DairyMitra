"""Combines the rule-based and the semantic intent decisions."""
from .nlu import CUSTOMER_FORM

RULE_TRUST = 0.7          # rule decisions at or above this are kept as they are
SEMANTIC_OVERRIDE = 0.62  # a weak rule decision yields to a clearly similar example
NO_CONCEPT_MIN = 0.6      # a message without a single known word needs a close match
UNKNOWN_MIN = 0.6         # when the rules found nothing (calibrated on the validation split)
# refusals and greetings are decided by the deterministic rules only
NEVER_SEMANTIC = {"security_refusal", "greeting", "thanks", "write_request"}


def combine(pq, text, sem):
    """Return pq with the final intent (pq is modified in place)."""
    if pq.intent != "unknown" and pq.confidence >= RULE_TRUST:
        return pq
    intent, similarity = sem.predict(text)
    if intent == "unknown" or intent in NEVER_SEMANTIC:
        return pq
    known = {c for c in pq.concepts if c not in ("THIS", "LAST", "TODAY", "YESTERDAY", "WHO")}
    if not known and pq.customer_kind == "none" and similarity < NO_CONCEPT_MIN:
        return pq
    if (pq.intent == "unknown" and similarity >= UNKNOWN_MIN) or similarity >= SEMANTIC_OVERRIDE:
        pq.intent = intent
        pq.confidence = round(min(0.9, similarity), 3)
        pq.source = "semantic"
        if pq.customer_kind in ("exact", "ambiguous", "unknown_number") and intent in CUSTOMER_FORM:
            pq.intent = CUSTOMER_FORM[intent]
    return pq
