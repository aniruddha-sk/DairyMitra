# DairyPro AI Assistant — feature inventory and root-cause analysis

Built from the actual routes in `app.py`, the templates and the MySQL schema
(`schema.sql` + migrations 001–004), 30 Nov 2026.

Legend: **Data** = answered from the dairy's own records; **Help** = explained
from the knowledge base; **No** = the application has no such feature, and the
assistant says so instead of inventing one.

## 1. Feature inventory

| Module (routes / tables) | Feature | Assistant | Intent(s) |
|---|---|---|---|
| Dashboard (`/`, `milk_collection`, `vendors`) | today's morning / evening milk, customer count | Data | `milk_total`, `customer_count`, `daily_summary` |
| Customers (`/add_vendor`, `/edit_vendor`, `/vendor_list`, `/delete_vendor`; `vendors`) | list, search, details, count | Data | `customer_list`, `customer_info`, `customer_count` |
| | add / edit / delete | Help (refuses to change) | `app_help`, `write_request` |
| | contact details | Data (owner only), bank details never | `customer_info` |
| | customer status (active/inactive) | **No** — not in DairyPro | — |
| | customer-wise milk, advances, food sack, statement | Data | `customer_milk`, `customer_advance`, `food_sack`, `customer_balance` |
| Milk collection, litre × rate (`/milk_collection`, `/submit_milk_ajax`, `/edit_entry`; `milk_collection`) | daily / slot / cow / buffalo / date / range / customer / history / averages / best & worst day / comparisons / trends / ranking | Data | `milk_total`, `milk_trend`, `milk_comparison`, `customer_milk`, `top_customers` |
| | amount (litres × `get_vendor_rate`) | Data (owner) | metric `amount` |
| | corrections | Help | `app_help` (`edit_entries`) |
| FAT/SNF (`fat_snf.*` blueprint; `fat_snf_milk_collection`, `fat_snf_charts`, `fat_snf_chart_values`, `fat_snf_calculation_settings`) | FAT/SNF entries, averages, amounts, unfinalised entries | Data | `fat_snf_summary`, `pending_entries` |
| | rate for a FAT/SNF value (chart or customer fixed rate) | Data | `fat_snf_rate` |
| | mode on/off | Data | `calc_mode` |
| | charts: create / version / activate | Help | `app_help` |
| Milk rates (`/milk_rate`, `/vendor_rate`; `milk_rates`, `vendor_milk_rates`) | current rates, customer rate, active charts | Data (owner) | `milk_rates` |
| | rate history list | Help (page) | `app_help` |
| Payments (`/calculation`, `/payment`, `/generate_bank_report`; computed by `build_statements`) | payable per period, per customer, totals | Data (owner) | `payment_summary`, `customer_balance` |
| | payment ledger: paid amounts, payment date, payment mode, "pending payment" | **No** — DairyPro stores no payment transactions; payable is computed (milk − food sack − advance deducted) | explained in the answer and docs |
| Advances (`/advance*`; `advance_transactions`) | given, deducted, outstanding, customer history | Data (owner) | `advances_given`, `advance_deductions`, `advance_outstanding`, `customer_advance` |
| Food sack (`/food_sack`, `/food_sack_rate`; `food_sack`, `food_sack_rates`) | distributed sacks, by item / customer, amount (owner), rates | Data | `food_sack`, `food_sack_rates` |
| | sack inventory / stock | **No** — DairyPro does not keep stock | — |
| Receipts (`/receipt_all_vendors`, `/receipt/<id>`) | printable receipts | Help (+ same figures via `customer_balance`) | `app_help` |
| Reports (`/milk_summary`, `/vendor_range_summary`, `/reports/*`, `/vehicle_milk_report`) | daily / weekly / monthly / yearly / customer reports | Data | `daily_summary`, `period_summary`, `milk_trend`, `customer_milk` |
| Staff (`/staff_list`, `/add_staff`…; `staff`) | counts | Data (owner) | `staff_info` |
| | add / disable / reset | Help | `app_help` |
| Offline sync (service worker, IndexedDB) | how it works, sync problems | Help (entries waiting on a phone are not visible to the server — said explicitly) | `app_help`, note in `pending_entries` |
| Account, login, OTP, password, language, theme, bank settings, backup | how-to | Help | `app_help` |
| Subscription (`/subscription`, `dp_*` tables) | status, trial days | Data | `subscription_status` |
| Customer portal (`/customer/*`) | how customers log in and what they see | Help | `app_help` |
| Milk prediction / vendor performance (`/milk_prediction`, `/vendor_performance`) | what they show | Help (estimates are not records) | `app_help` |

## 2. Root-cause analysis of "aaj kiti dudh jama zale" → "…mahiti sapadli nahi (aaj)"

Investigated on the developer database (aggregate counts only):

| Check | Result |
|---|---|
| Understanding | correct: `milk_total`, date = today, Roman Marathi — for this question and 9 other phrasings |
| Query | ran without error on both `milk_collection` and `fat_snf_milk_collection` |
| Data | **no entries for 30/11/2026** in any dairy of that database; latest litre-rate entries 24/11/2026, latest FAT/SNF entries 17/11/2026 |

So the answer was factually right but worded like a failure ("information not
found"), which is why it looked inconsistent with other questions that hit dates
with data. Fixes:

1. No-data answers now say what is true and what is known, from the dairy's
   own records, e.g. "आज अजून दुधाची कोणतीही नोंद झालेली नाही. शेवटची नोंद
   24/11/2026 रोजी: … L (… नोंदी)." (tested: `test_no_entry_today_says_so_and_shows_last_collection`)
2. Every reply carries an explicit `status`: `SUCCESS`, `NO_DATA`, `QUERY_ERROR`
   (database failure — never reported as "no data"), `CLARIFICATION_REQUIRED`,
   `INVALID_QUERY` (not understood / refused), `NOT_PERMITTED` (owner-only data
   asked by staff).

Other root causes found while testing the requirement's examples:

| Symptom | Cause | Fix |
|---|---|---|
| "ramesh cha balance" (no Ramesh in the dairy) answered with milk rates | fuzzy matching turned "rames" into "rates" | words before a possessive (cha/ne/la/ka) are only read as dairy words if they are plausible there; otherwise "customer not found" |
| "…sarvat **kami** dudh kontya divashi" gave the highest day | "sarvat" (most) was treated as "more" | separate superlative concept; "kami" decides |
| "monthly report for last month" used this month | the bare word "monthly" created its own period | an explicit period always wins |
| "kiti azli" (typo of zali) read as "today" | fuzzy match to "aajchi" | near-misses of filler words are filler words |
| "vitthal mor", "Suntia Kale" not matched | short / vowel-tail spelling differences | name matcher compares prefixes and vowel-less tails (a name typed together with the next word, "Kalemilk", is still not matched) |
| "Ramesh cha hishob sang" computed a default month | money for a period the user did not give | asks "which period?" with buttons; "ya mahinyacha" answers it |
| weak similarity guesses for unrelated text | threshold too low when rules found nothing | calibrated to 0.6 on the validation split |
| "aaj havaman kasa ahe" treated as a help question | any "kasa/how" meant help | help needs a DairyPro subject |
| money intents chosen only by similarity / a model | could run a financial query on a guess | below 0.7 confidence the user must confirm first |

## 3. What was evaluated and not adopted

* **Multilingual embedding models (multilingual-e5, BGE-M3)**: not added. They
  need PyTorch + `sentence-transformers` (not in `requirements.txt`; several
  hundred MB to install, 0.5–2 GB model files, seconds of cold start per
  gunicorn worker on Railway). The local stack already answers in ~3 ms with
  95.8 % intent accuracy on untuned questions, and the knowledge base can
  blend in API embeddings (`python -m assistant.kb build --embed`). A local
  embedding model can be evaluated later against the same holdout with
  `python -m assistant.evaluate --split holdout` before any decision.
* **FAISS**: not available in the project and unnecessary for 29 articles and
  ~1,100 labelled questions (sparse matrix products take microseconds).
* **Fine-tuning a classifier/model**: not justified by the measurements; the
  labelled set is too small to fine-tune reliably and the errors are mostly
  typing mistakes at the start of words.
