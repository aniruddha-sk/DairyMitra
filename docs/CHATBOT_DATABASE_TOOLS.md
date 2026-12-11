# DairyPro AI Assistant — read-only database tools

All tools live in `assistant/tools.py` (`DataTools`). Each is constructed with a
`TenantContext` built by the route from the session; **no tool takes a tenant
id as an argument**. Every SQL statement filters on `ctx.user_id`, is a fixed
parameterised SELECT, and passes through `ReadOnlyCursor` (rejects anything but
one SELECT). The whole question runs inside `START TRANSACTION READ ONLY`, so the
database itself refuses writes, including from reused application helpers.

Common validation: dates must be `date` objects, `start <= end`, range ≤ 366
days; slot ∈ {morning, evening}; milk type ∈ {cow, buffalo}; customer ids must
exist in this dairy's directory; every list is LIMITed.

| Tool | Reads | Returns | Role |
|---|---|---|---|
| `directory()` | `vendors` | id, name, name_en, milk type (≤ 5000) | owner, staff |
| `customer_count()` | `vendors` | total / cow / buffalo / both | owner, staff |
| `customer_list(limit≤100)` | `vendors` | id, name, type | owner, staff |
| `customer_info(id)` | `vendors`, both milk tables | id, names, type, last entry; address & phone **owner only**; bank details **never** | owner, staff |
| `milk_totals(start, end, slot?, type?, customer?, with_amount)` | `milk_collection` + `fat_snf_milk_collection` | slot × type grid of litres/entries, customers, days; amount (owner) | owner, staff (amount owner) |
| `milk_by_day(...)` | both milk tables | litres per date, max/min day, averages | owner, staff |
| `milk_by_customer(start, end, slot?, type?, order, limit≤50)` | both milk tables | ranked customers | owner, staff |
| `pending(start, end, slot?)` | `fat_snf_milk_collection.status`, `vendors`, both milk tables | FAT/SNF entries `saved` (not final); for one day, customers with no entry | owner, staff |
| `advances(start, end, kind, customer?)` | `advance_transactions` | totals and per-customer amounts | owner |
| `advance_balances(as_of)` | `advance_transactions` | remaining = advances − deductions ≤ date (> 0) | owner |
| `customer_advance(id, as_of)` | `advance_transactions` | totals, balance, last transactions | owner |
| `food_sacks(start, end, customer?)` | `food_sack` ⨝ `food_sack_rates` (same tenant) | qty by item and customer; amounts owner only | owner, staff |
| `statements(start, end, customer?)` | via `build_statements` | milk, food, deduction, payable, remaining advance | owner |
| `fat_snf(start, end, customer?, slot?, type?)` | `fat_snf_milk_collection` | quantity-weighted avg FAT/SNF, litres, (amount, avg rate owner), records ≤ 62 | owner, staff (money owner) |
| `fat_snf_rate(type, fat, snf, date, customer?)` | via `resolve_fsn_rate` / `find_rate` | exact chart rate, fixed customer rate, or the reason it is missing | owner, staff (as the collection page) |
| `rates(date, customer?)` | `milk_rates`, `fat_snf_charts`, via `get_vendor_rate`, `vendor_milk_rates` | default rates, active charts, customer rate | owner |
| `food_sack_rates()` | `food_sack_rates` | active items (rates owner only) | owner, staff |
| `staff_info()` | `staff` (by `owner_id`) | counts only (no e-mails) | owner |
| `subscription()` | via `subscription_state` | status, days left | owner, staff |
| `day_summary(day)` / `period_summary(start, end)` | the tools above | combined report | owner, staff (money owner) |

## Business rules reused (not re-implemented)

* **Litre-rate amount**: `get_vendor_rate` (customer special rate, else the
  default rate valid on the entry date). Entries with no rate are counted at ₹0
  and the answer says how many.
* **FAT/SNF amount**: the `rate` and `amount` stored on each entry.
* **Payable**: `build_statements`: `milk − food sack − advance deducted in the
  period`; remaining advance = all advances − all deductions up to the end date.
* **FAT/SNF rate look-up**: `resolve_fsn_rate` (customer fixed rate first) /
  `find_rate` (exact match in the active chart; never nearest, never ₹0).
* **"Pending"**: only what the application records — FAT/SNF entries whose slot
  was not finalised (`status = 'saved'`). Customers without an entry are listed
  as "no milk entry", with a note that this is not necessarily pending. Entries
  waiting in a phone's offline queue are invisible to the server and the answer
  says so.

## Performance

Typical question: 1 directory query + 2–6 indexed aggregate queries (existing
indexes `idx_milk_user_date`, `idx_fat_snf_collection_user_date`,
`idx_advance_user_date`, `idx_food_user_date`, …). Pricing litre-rate milk for a
period groups by customer/date/slot/type and is capped at 60,000 rows (the
answer then points to the Calculation page). No result is cached across
requests (the per-request rate cache of the application is reused).
