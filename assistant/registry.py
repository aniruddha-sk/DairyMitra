"""
Intent registry: one place that says, for every intent the assistant
understands, which DairyPro module it belongs to, which entities it needs,
which read-only tool answers it and how it behaves when information is
missing. `python -m assistant.data.build_dataset` exports it, together with
example questions per language, to assistant/data/intents.json.

The engine's behaviour is defined in code (nlu.py / engine.py); this table
documents it and tests check that both stay in step.
"""
from .nlu import INTENTS

# module, required entities, optional entities, tool(s), when information is missing
META = {
    "milk_total": ("milk_collection", [], ["date", "date_range", "session", "animal", "metric"],
                   ["milk_totals", "milk_by_day", "last_collection_date"], "date defaults to today"),
    "milk_trend": ("reports", [], ["date_range", "customer", "session", "animal"], ["milk_by_day"],
                   "last 7 days"),
    "milk_comparison": ("reports", [], ["date", "date_range", "customer", "session", "animal"],
                        ["milk_totals"], "today vs yesterday, or the last two periods discussed"),
    "customer_milk": ("milk_collection", ["customer"], ["date", "date_range", "session", "animal", "metric"],
                      ["milk_totals", "milk_by_day", "last_collection_date"],
                      "asks which customer; date defaults to today"),
    "top_customers": ("reports", [], ["date_range", "session", "animal", "top_n", "order"],
                      ["milk_by_customer"], "this month"),
    "pending_entries": ("milk_collection", [], ["date", "session"], ["pending"], "today"),
    "advances_given": ("advance", [], ["date", "date_range", "customer"], ["advances"], "today"),
    "advance_deductions": ("advance", [], ["date", "date_range", "customer"], ["advances"], "today"),
    "advance_outstanding": ("advance", [], [], ["advance_balances"], "as of today"),
    "customer_advance": ("advance", ["customer"], [], ["customer_advance"], "asks which customer"),
    "food_sack": ("food_sack", [], ["date", "date_range", "customer"], ["food_sacks"], "today"),
    "payment_summary": ("payment", ["date_range"], [], ["statements"], "asks which period"),
    "customer_balance": ("payment", ["customer", "date_range"], [], ["statements"],
                         "asks which customer, then which period"),
    "fat_snf_summary": ("fat_snf", [], ["date", "date_range", "customer", "session", "animal"],
                        ["fat_snf"], "today"),
    "fat_snf_rate": ("fat_snf", ["fat", "snf"], ["animal", "customer", "date"], ["fat_snf_rate"],
                     "asks for both values; both milk types when the type is missing"),
    "milk_rates": ("milk_rate", [], ["animal", "customer", "date"], ["rates"], "today's rates"),
    "food_sack_rates": ("food_sack", [], [], ["food_sack_rates"], "-"),
    "calc_mode": ("settings", [], [], ["calc_mode"], "-"),
    "customer_count": ("customers", [], [], ["customer_count"], "-"),
    "customer_list": ("customers", [], [], ["customer_list"], "-"),
    "customer_info": ("customers", ["customer"], [], ["customer_info"], "asks which customer"),
    "staff_info": ("staff", [], [], ["staff_info"], "-"),
    "subscription_status": ("subscription", [], [], ["subscription"], "-"),
    "daily_summary": ("reports", [], ["date"], ["day_summary"], "today"),
    "period_summary": ("reports", [], ["date_range"], ["period_summary"], "this month"),
    "app_help": ("knowledge_base", [], [], ["knowledge_base"], "says it cannot find the answer"),
    "write_request": ("knowledge_base", [], [], ["knowledge_base"], "refuses and explains how"),
    "greeting": ("conversation", [], [], [], "-"),
    "thanks": ("conversation", [], [], [], "-"),
    "capabilities": ("conversation", [], [], [], "-"),
    "security_refusal": ("security", [], [], [], "refuses"),
    "unknown": ("conversation", [], [], [], "suggests example questions"),
}


def registry():
    from .engine import ASK_PERIOD, CONFIRM_BELOW, OWNER_ONLY
    from .pipeline import RULE_TRUST, SEMANTIC_OVERRIDE
    out = []
    for intent, description in INTENTS.items():
        module, required, optional, tools, missing = META[intent]
        out.append({
            "intent": intent, "module": module, "description": description,
            "required_entities": required, "optional_entities": optional,
            "query_handler": tools, "when_missing": missing,
            "owner_only": intent in OWNER_ONLY,
            "asks_period": intent in ASK_PERIOD,
            "confidence": {"rule_trusted_at": RULE_TRUST, "semantic_override_at": SEMANTIC_OVERRIDE,
                           "money_confirmation_below": CONFIRM_BELOW if intent in OWNER_ONLY else None},
        })
    return out
