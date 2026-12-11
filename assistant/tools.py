"""
Read-only DairyPro data tools used by the assistant.

Security model
* `TenantContext` is built by the Flask route from the signed server-side
  session. No tool accepts a tenant id from the user or from a language
  model, and every query filters on `ctx.user_id`.
* Every statement goes through `ReadOnlyCursor`, which refuses anything but a
  single SELECT, and the whole request runs inside a MySQL
  `START TRANSACTION READ ONLY` (see `Backend.read_only`), so even the
  reused business helpers cannot write.
* Inputs are validated (dates, ranges <= 366 days, enums, numeric limits)
  and every list is LIMITed.
* Money (amounts, payments, advances, balances, rates) is owner-only, exactly
  like the application's pages: staff see quantities only.

Pricing is never re-implemented here: litre-rate milk is priced with the
application's `get_vendor_rate`, FAT/SNF milk uses the rate and amount stored
on each entry, statements use `build_statements` and FAT/SNF rate look-ups
use `resolve_fsn_rate` / `find_rate`.
"""
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

MAX_RANGE_DAYS = 366
MAX_PRICED_ROWS = 60000
PAISE = Decimal("0.01")
ZERO = Decimal("0.00")
SLOTS = ("morning", "evening")
ANIMALS = ("cow", "buffalo")


class ToolError(Exception):
    """A validation or permission problem the user should be told about."""

    def __init__(self, code, **info):
        super().__init__(code)
        self.code = code
        self.info = info


@dataclass(frozen=True)
class TenantContext:
    user_id: int
    role: str                 # "owner" or "staff"
    staff_id: int = None

    def __post_init__(self):
        if not isinstance(self.user_id, int) or self.user_id <= 0:
            raise ValueError("invalid tenant")
        if self.role not in ("owner", "staff"):
            raise ValueError("invalid role")

    @property
    def is_owner(self):
        return self.role == "owner"

    @property
    def actor(self):
        return "owner" if self.is_owner else f"staff:{self.staff_id or 0}"


_SELECT_ONLY = re.compile(r"^\s*(SELECT|WITH)\b", re.I)


class ReadOnlyCursor:
    """Wraps a DB-API cursor; refuses anything that is not one SELECT."""

    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql, params=()):
        body = sql.strip().rstrip(";")
        if not _SELECT_ONLY.match(body) or ";" in body:
            raise PermissionError("assistant tools are read-only")
        return self._cursor.execute(body, tuple(params))

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    def close(self):
        return self._cursor.close()


def money(value):
    return Decimal(str(value or 0)).quantize(PAISE, rounding=ROUND_HALF_UP)


def litres(value):
    return Decimal(str(value or 0)).quantize(PAISE, rounding=ROUND_HALF_UP)


def _check_range(start, end):
    if not isinstance(start, date) or not isinstance(end, date):
        raise ToolError("invalid_date")
    if start > end:
        raise ToolError("invalid_range")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise ToolError("range_too_long", max_days=MAX_RANGE_DAYS)


def _check_choice(value, allowed):
    if value is not None and value not in allowed:
        raise ToolError("invalid_filter")
    return value


class DataTools:
    def __init__(self, ctx, backend):
        if not isinstance(ctx, TenantContext):
            raise TypeError("TenantContext required")
        self.ctx = ctx
        self.backend = backend
        self._directory = None

    # ---------------------------------------------------------------- core
    def _rows(self, sql, params):
        cur = ReadOnlyCursor(self.backend.cursor())
        try:
            cur.execute(sql, params)
            return list(cur.fetchall())
        finally:
            cur.close()

    def _one(self, sql, params):
        rows = self._rows(sql, params)
        return rows[0] if rows else {}

    def require_owner(self):
        if not self.ctx.is_owner:
            raise ToolError("owner_only")

    @property
    def uid(self):
        return self.ctx.user_id

    def today(self):
        return self.backend.today()

    def calc_mode(self):
        return self.backend.calc_mode(self.uid)

    # ------------------------------------------------------------ customers
    def directory(self):
        if self._directory is None:
            self._directory = self._rows(
                "SELECT vendor_id, name, name_en, milk_type FROM vendors WHERE user_id = %s "
                "ORDER BY vendor_id LIMIT 5000", (self.uid,))
        return self._directory

    def vendor_name(self, vendor_id):
        for v in self.directory():
            if int(v["vendor_id"]) == int(vendor_id):
                return v.get("name") or v.get("name_en") or str(vendor_id)
        return str(vendor_id)

    def customer_count(self):
        row = self._one(
            "SELECT COUNT(*) AS n, COALESCE(SUM(milk_type = 'cow'),0) AS cow, "
            "COALESCE(SUM(milk_type = 'buffalo'),0) AS buffalo, "
            "COALESCE(SUM(milk_type = 'both'),0) AS both_types FROM vendors WHERE user_id = %s",
            (self.uid,))
        return {"total": int(row.get("n") or 0), "cow": int(row.get("cow") or 0),
                "buffalo": int(row.get("buffalo") or 0), "both": int(row.get("both_types") or 0)}

    def customer_list(self, limit=50):
        limit = max(1, min(int(limit), 100))
        rows = self.directory()
        return {"total": len(rows),
                "customers": [{"vendor_id": int(r["vendor_id"]), "name": r["name"],
                               "milk_type": r["milk_type"]} for r in rows[:limit]],
                "truncated": len(rows) > limit}

    def customer_info(self, vendor_id):
        vid = self._vid(vendor_id)
        row = self._one(
            "SELECT vendor_id, name, name_en, milk_type, address, phone FROM vendors "
            "WHERE user_id = %s AND vendor_id = %s", (self.uid, vid))
        if not row:
            raise ToolError("customer_not_found")
        last = self._one(
            "SELECT MAX(d) AS last_date FROM ("
            " SELECT MAX(date) AS d FROM milk_collection WHERE user_id = %s AND vendor_id = %s"
            " UNION ALL SELECT MAX(collection_date) FROM fat_snf_milk_collection"
            " WHERE user_id = %s AND vendor_id = %s) x", (self.uid, vid, self.uid, vid))
        info = {"vendor_id": int(row["vendor_id"]), "name": row["name"],
                "name_en": row.get("name_en"), "milk_type": row["milk_type"],
                "last_entry": last.get("last_date")}
        if self.ctx.is_owner:
            # contact details are shown on owner pages only; bank details never
            info["address"] = row.get("address")
            info["phone"] = row.get("phone")
        return info

    def _vid(self, vendor_id):
        try:
            vid = int(vendor_id)
        except (TypeError, ValueError):
            raise ToolError("customer_not_found")
        if vid <= 0 or not any(int(v["vendor_id"]) == vid for v in self.directory()):
            raise ToolError("customer_not_found")
        return vid

    # ----------------------------------------------------------------- milk
    def _milk_filters(self, session, animal, vendor_id, date_col):
        _check_choice(session, SLOTS)
        _check_choice(animal, ANIMALS)
        sql, params = "", []
        if session:
            sql += " AND slot = %s"
            params.append(session)
        if animal:
            sql += " AND milk_type = %s"
            params.append(animal)
        if vendor_id is not None:
            sql += " AND vendor_id = %s"
            params.append(self._vid(vendor_id))
        return sql, params

    def milk_totals(self, start, end, session=None, animal=None, vendor_id=None,
                    with_amount=False):
        """Litres (and, for the owner, the amount) from BOTH collection systems."""
        _check_range(start, end)
        if with_amount:
            self.require_owner()
        f_sql, f_params = self._milk_filters(session, animal, vendor_id, "date")
        grid = {s: {a: {"litres": ZERO, "entries": 0, "amount": ZERO} for a in ANIMALS}
                for s in SLOTS}
        for r in self._rows(
                "SELECT slot, milk_type, COUNT(*) AS n, COALESCE(SUM(quantity),0) AS l "
                "FROM milk_collection WHERE user_id = %s AND date BETWEEN %s AND %s" + f_sql
                + " GROUP BY slot, milk_type", [self.uid, start, end] + f_params):
            cell = grid[r["slot"]][r["milk_type"]]
            cell["litres"] += litres(r["l"])
            cell["entries"] += int(r["n"])
        fsn_amount = ZERO
        for r in self._rows(
                "SELECT slot, milk_type, COUNT(*) AS n, COALESCE(SUM(quantity),0) AS l, "
                "COALESCE(SUM(amount),0) AS a FROM fat_snf_milk_collection "
                "WHERE user_id = %s AND collection_date BETWEEN %s AND %s" + f_sql
                + " GROUP BY slot, milk_type", [self.uid, start, end] + f_params):
            cell = grid[r["slot"]][r["milk_type"]]
            cell["litres"] += litres(r["l"])
            cell["entries"] += int(r["n"])
            cell["amount"] += money(r["a"])
            fsn_amount += money(r["a"])
        stats = self._one(
            "SELECT COUNT(DISTINCT vendor_id) AS customers, COUNT(DISTINCT d) AS days FROM ("
            " SELECT vendor_id, date AS d FROM milk_collection WHERE user_id = %s"
            " AND date BETWEEN %s AND %s" + f_sql +
            " UNION ALL SELECT vendor_id, collection_date FROM fat_snf_milk_collection"
            " WHERE user_id = %s AND collection_date BETWEEN %s AND %s" + f_sql + ") x",
            [self.uid, start, end] + f_params + [self.uid, start, end] + f_params)
        total = sum((grid[s][a]["litres"] for s in SLOTS for a in ANIMALS), ZERO)
        result = {
            "start": start, "end": end, "grid": grid, "total_litres": total,
            "entries": sum(grid[s][a]["entries"] for s in SLOTS for a in ANIMALS),
            "customers": int(stats.get("customers") or 0), "days": int(stats.get("days") or 0),
            "by_slot": {s: sum((grid[s][a]["litres"] for a in ANIMALS), ZERO) for s in SLOTS},
            "by_animal": {a: sum((grid[s][a]["litres"] for s in SLOTS), ZERO) for a in ANIMALS},
        }
        if with_amount:
            general_amount, missing_rate, too_many = self._general_amount(
                start, end, f_sql, f_params, grid)
            result["amount"] = None if too_many else money(general_amount + fsn_amount)
            result["rate_missing_entries"] = missing_rate
            result["amount_too_large"] = too_many
        return result

    def _general_amount(self, start, end, f_sql, f_params, grid):
        """Litre-rate milk priced with the application's get_vendor_rate."""
        rows = self._rows(
            "SELECT vendor_id, date, slot, milk_type, SUM(quantity) AS q FROM milk_collection "
            "WHERE user_id = %s AND date BETWEEN %s AND %s" + f_sql
            + " GROUP BY vendor_id, date, slot, milk_type LIMIT " + str(MAX_PRICED_ROWS + 1),
            [self.uid, start, end] + f_params)
        if len(rows) > MAX_PRICED_ROWS:
            return ZERO, 0, True
        total, missing = ZERO, 0
        for r in rows:
            rate = Decimal(str(self.backend.vendor_rate(r["vendor_id"], r["milk_type"], r["date"],
                                                        self.uid) or 0))
            if rate <= 0:
                missing += 1
            amount = money(Decimal(str(r["q"] or 0)) * rate)
            total += amount
            grid[r["slot"]][r["milk_type"]]["amount"] += amount
        return total, missing, False

    def last_collection_date(self, on_or_before, session=None, animal=None, vendor_id=None):
        """The latest date (<= on_or_before) with any milk entry, or None."""
        f_sql, f_params = self._milk_filters(session, animal, vendor_id, "date")
        row = self._one(
            "SELECT MAX(d) AS d FROM ("
            " SELECT MAX(date) AS d FROM milk_collection WHERE user_id = %s AND date <= %s" + f_sql +
            " UNION ALL SELECT MAX(collection_date) FROM fat_snf_milk_collection"
            " WHERE user_id = %s AND collection_date <= %s" + f_sql + ") x",
            [self.uid, on_or_before] + f_params + [self.uid, on_or_before] + f_params)
        return row.get("d")

    def milk_by_day(self, start, end, session=None, animal=None, vendor_id=None):
        _check_range(start, end)
        f_sql, f_params = self._milk_filters(session, animal, vendor_id, "date")
        per_day = defaultdict(lambda: ZERO)
        for r in self._rows(
                "SELECT date AS d, SUM(quantity) AS l FROM milk_collection WHERE user_id = %s "
                "AND date BETWEEN %s AND %s" + f_sql + " GROUP BY date",
                [self.uid, start, end] + f_params):
            per_day[r["d"]] += litres(r["l"])
        for r in self._rows(
                "SELECT collection_date AS d, SUM(quantity) AS l FROM fat_snf_milk_collection "
                "WHERE user_id = %s AND collection_date BETWEEN %s AND %s" + f_sql
                + " GROUP BY collection_date", [self.uid, start, end] + f_params):
            per_day[r["d"]] += litres(r["l"])
        days = [{"date": d, "litres": per_day[d]} for d in sorted(per_day)]
        total = sum((d["litres"] for d in days), ZERO)
        span = (end - start).days + 1
        out = {"start": start, "end": end, "days": days, "total_litres": total,
               "days_with_milk": len(days), "span_days": span}
        if days:
            hi = max(days, key=lambda d: (d["litres"], d["date"]))
            lo = min(days, key=lambda d: (d["litres"], d["date"]))
            out.update(max_day=hi, min_day=lo,
                       avg_per_collection_day=money(total / len(days)),
                       avg_per_calendar_day=money(total / span))
        return out

    def milk_by_customer(self, start, end, session=None, animal=None, order="desc", limit=10):
        _check_range(start, end)
        _check_choice(order, ("asc", "desc"))
        limit = max(1, min(int(limit or 10), 50))
        f_sql, f_params = self._milk_filters(session, animal, None, "date")
        per = defaultdict(lambda: ZERO)
        for r in self._rows(
                "SELECT vendor_id, SUM(quantity) AS l FROM milk_collection WHERE user_id = %s "
                "AND date BETWEEN %s AND %s" + f_sql + " GROUP BY vendor_id",
                [self.uid, start, end] + f_params):
            per[int(r["vendor_id"])] += litres(r["l"])
        for r in self._rows(
                "SELECT vendor_id, SUM(quantity) AS l FROM fat_snf_milk_collection "
                "WHERE user_id = %s AND collection_date BETWEEN %s AND %s" + f_sql
                + " GROUP BY vendor_id", [self.uid, start, end] + f_params):
            per[int(r["vendor_id"])] += litres(r["l"])
        ranked = sorted(per.items(), key=lambda kv: (kv[1], -kv[0]), reverse=(order == "desc"))
        return {"start": start, "end": end, "order": order, "suppliers": len(per),
                "total_litres": sum(per.values(), ZERO),
                "rows": [{"vendor_id": vid, "name": self.vendor_name(vid), "litres": l}
                         for vid, l in ranked[:limit]]}

    # -------------------------------------------------------------- pending
    def pending(self, start, end, session=None):
        """What the application itself records as not finished:
        * FAT/SNF entries still 'saved' (the slot was not finalised);
        * for one day: customers with no milk entry yet in that slot.
        Entries waiting on a device (offline queue) are not visible here."""
        _check_range(start, end)
        _check_choice(session, SLOTS)
        s_sql, s_params = (" AND slot = %s", [session]) if session else ("", [])
        saved = self._rows(
            "SELECT collection_date AS d, slot, COUNT(*) AS n, COALESCE(SUM(quantity),0) AS l "
            "FROM fat_snf_milk_collection WHERE user_id = %s AND collection_date BETWEEN %s AND %s "
            "AND status = 'saved'" + s_sql + " GROUP BY collection_date, slot "
            "ORDER BY collection_date, slot LIMIT 400", [self.uid, start, end] + s_params)
        out = {"start": start, "end": end, "session": session, "mode": self.calc_mode(),
               "unfinalized": [{"date": r["d"], "slot": r["slot"], "entries": int(r["n"]),
                                "litres": litres(r["l"])} for r in saved],
               "unfinalized_entries": sum(int(r["n"]) for r in saved)}
        if start == end:
            total = len(self.directory())
            missing = self._rows(
                "SELECT v.vendor_id, v.name FROM vendors v WHERE v.user_id = %s "
                "AND NOT EXISTS (SELECT 1 FROM milk_collection m WHERE m.user_id = v.user_id "
                "  AND m.vendor_id = v.vendor_id AND m.date = %s" + s_sql.replace("slot", "m.slot") + ") "
                "AND NOT EXISTS (SELECT 1 FROM fat_snf_milk_collection f WHERE f.user_id = v.user_id "
                "  AND f.vendor_id = v.vendor_id AND f.collection_date = %s"
                + s_sql.replace("slot", "f.slot") + ") ORDER BY v.vendor_id LIMIT 500",
                [self.uid, start] + s_params + [start] + s_params)
            out.update(total_customers=total, no_entry_count=len(missing),
                       no_entry=[{"vendor_id": int(r["vendor_id"]), "name": r["name"]}
                                 for r in missing[:60]])
        return out

    # ------------------------------------------------------------- advances
    def advances(self, start, end, kind="advance", vendor_id=None):
        self.require_owner()
        _check_range(start, end)
        _check_choice(kind, ("advance", "deduction"))
        v_sql, v_params = ("", [])
        if vendor_id is not None:
            v_sql, v_params = " AND vendor_id = %s", [self._vid(vendor_id)]
        total = self._one(
            "SELECT COUNT(*) AS n, COALESCE(SUM(amount),0) AS total, "
            "COUNT(DISTINCT vendor_id) AS customers FROM advance_transactions "
            "WHERE user_id = %s AND transaction_type = %s AND transaction_date BETWEEN %s AND %s"
            + v_sql, [self.uid, kind, start, end] + v_params)
        per = self._rows(
            "SELECT vendor_id, COUNT(*) AS n, SUM(amount) AS total FROM advance_transactions "
            "WHERE user_id = %s AND transaction_type = %s AND transaction_date BETWEEN %s AND %s"
            + v_sql + " GROUP BY vendor_id ORDER BY total DESC, vendor_id LIMIT 50",
            [self.uid, kind, start, end] + v_params)
        return {"start": start, "end": end, "kind": kind, "count": int(total.get("n") or 0),
                "total": money(total.get("total")), "customers": int(total.get("customers") or 0),
                "rows": [{"vendor_id": int(r["vendor_id"]), "name": self.vendor_name(r["vendor_id"]),
                          "count": int(r["n"]), "amount": money(r["total"])} for r in per]}

    def advance_balances(self, as_of=None, limit=20):
        """Remaining advance per customer, same rule as the statements:
        all advances - all deductions up to the date (never below zero)."""
        self.require_owner()
        as_of = as_of or self.today()
        rows = self._rows(
            "SELECT vendor_id, "
            " SUM(CASE WHEN transaction_type = 'advance' THEN amount ELSE 0 END) - "
            " SUM(CASE WHEN transaction_type = 'deduction' THEN amount ELSE 0 END) AS bal "
            "FROM advance_transactions WHERE user_id = %s AND transaction_date <= %s "
            "GROUP BY vendor_id HAVING bal > 0 ORDER BY bal DESC, vendor_id LIMIT 1000",
            (self.uid, as_of))
        limit = max(1, min(int(limit), 50))
        return {"as_of": as_of, "customers": len(rows),
                "total": money(sum((Decimal(str(r["bal"])) for r in rows), ZERO)),
                "rows": [{"vendor_id": int(r["vendor_id"]), "name": self.vendor_name(r["vendor_id"]),
                          "balance": money(r["bal"])} for r in rows[:limit]]}

    def customer_advance(self, vendor_id, as_of=None, limit=10):
        self.require_owner()
        vid = self._vid(vendor_id)
        as_of = as_of or self.today()
        totals = self._one(
            "SELECT COALESCE(SUM(CASE WHEN transaction_type='advance' THEN amount END),0) AS adv, "
            "COALESCE(SUM(CASE WHEN transaction_type='deduction' THEN amount END),0) AS ded, "
            "COUNT(*) AS n FROM advance_transactions WHERE user_id = %s AND vendor_id = %s "
            "AND transaction_date <= %s", (self.uid, vid, as_of))
        recent = self._rows(
            "SELECT transaction_date AS d, transaction_type AS t, amount FROM advance_transactions "
            "WHERE user_id = %s AND vendor_id = %s AND transaction_date <= %s "
            "ORDER BY transaction_date DESC, id DESC LIMIT %s",
            (self.uid, vid, as_of, max(1, min(int(limit), 30))))
        adv, ded = money(totals.get("adv")), money(totals.get("ded"))
        return {"vendor_id": vid, "name": self.vendor_name(vid), "as_of": as_of,
                "total_advance": adv, "total_deduction": ded,
                "balance": max(money(adv - ded), ZERO), "transactions": int(totals.get("n") or 0),
                "recent": [{"date": r["d"], "type": r["t"], "amount": money(r["amount"])}
                           for r in recent]}

    # ------------------------------------------------------------ food sack
    def food_sacks(self, start, end, vendor_id=None):
        _check_range(start, end)
        v_sql, v_params = ("", [])
        if vendor_id is not None:
            v_sql, v_params = " AND fs.vendor_id = %s", [self._vid(vendor_id)]
        by_item = self._rows(
            "SELECT r.name AS item, COALESCE(SUM(fs.sack_qty),0) AS qty, "
            "COALESCE(SUM(fs.total_cost),0) AS total, COUNT(DISTINCT fs.vendor_id) AS customers "
            "FROM food_sack fs JOIN food_sack_rates r ON r.id = fs.sack_rate_id "
            "AND r.user_id = fs.user_id WHERE fs.user_id = %s AND fs.date BETWEEN %s AND %s"
            + v_sql + " GROUP BY r.name ORDER BY qty DESC LIMIT 30",
            [self.uid, start, end] + v_params)
        per = self._rows(
            "SELECT fs.vendor_id, COALESCE(SUM(fs.sack_qty),0) AS qty, "
            "COALESCE(SUM(fs.total_cost),0) AS total FROM food_sack fs "
            "WHERE fs.user_id = %s AND fs.date BETWEEN %s AND %s" + v_sql
            + " GROUP BY fs.vendor_id ORDER BY qty DESC, fs.vendor_id LIMIT 50",
            [self.uid, start, end] + v_params)
        show_money = self.ctx.is_owner
        out = {"start": start, "end": end, "show_money": show_money,
               "total_qty": sum(int(r["qty"]) for r in by_item),
               "customers": len(per),
               "items": [{"name": r["item"], "qty": int(r["qty"]),
                          **({"amount": money(r["total"])} if show_money else {})} for r in by_item],
               "rows": [{"vendor_id": int(r["vendor_id"]), "name": self.vendor_name(r["vendor_id"]),
                         "qty": int(r["qty"]),
                         **({"amount": money(r["total"])} if show_money else {})} for r in per]}
        if show_money:
            out["total_amount"] = money(sum((Decimal(str(r["total"])) for r in by_item), ZERO))
        return out

    # ------------------------------------------------------------ statements
    def statements(self, start, end, vendor_id=None, limit=15):
        """Payable = milk amount - food sack - advance deducted in the period
        (the application's build_statements, unchanged)."""
        self.require_owner()
        _check_range(start, end)
        vendors = self.directory()
        if vendor_id is not None:
            vid = self._vid(vendor_id)
            vendors = [v for v in vendors if int(v["vendor_id"]) == vid]
        full = [{"vendor_id": int(v["vendor_id"]), "name": v["name"], "milk_type": v["milk_type"],
                 "address": None, "phone": None} for v in vendors]
        statements = self.backend.build_statements(self.uid, start, end, full)
        rows, totals = [], {"milk": ZERO, "food": ZERO, "deduction": ZERO, "final": ZERO,
                            "remaining_advance": ZERO, "litres": ZERO}
        for st in statements:
            l = sum((sec["litres"] for sec in st["sections"]), ZERO) + sum(
                (g[0] for g in st["general"].values()), ZERO)
            row = {"vendor_id": int(st["vendor"]["vendor_id"]), "name": st["vendor"]["name"],
                   "litres": litres(l), "milk": money(st["milk_total"]),
                   "food": money(st["food"]["total"]), "deduction": money(st["period_deduction"]),
                   "final": money(st["final"]), "remaining_advance": money(st["remaining_advance"]),
                   "active": bool(st["has_activity"])}
            for k in ("milk", "food", "deduction", "final", "remaining_advance", "litres"):
                totals[k] += row[k]
            rows.append(row)
        active = [r for r in rows if r["active"]]
        active.sort(key=lambda r: r["final"], reverse=True)
        return {"start": start, "end": end, "totals": totals, "customers": len(active),
                "rows": (rows if vendor_id is not None else active[:max(1, min(int(limit), 50))])}

    # --------------------------------------------------------------- FAT/SNF
    def fat_snf(self, start, end, vendor_id=None, session=None, animal=None):
        _check_range(start, end)
        f_sql, f_params = self._milk_filters(session, animal, vendor_id, "collection_date")
        by_type = self._rows(
            "SELECT milk_type, COUNT(*) AS n, COALESCE(SUM(quantity),0) AS l, "
            "COALESCE(SUM(amount),0) AS a, SUM(fat * quantity) AS fq, SUM(snf * quantity) AS sq, "
            "COALESCE(SUM(status = 'saved'),0) AS unfinal FROM fat_snf_milk_collection "
            "WHERE user_id = %s AND collection_date BETWEEN %s AND %s" + f_sql
            + " GROUP BY milk_type", [self.uid, start, end] + f_params)
        show_money = self.ctx.is_owner
        types = {}
        for r in by_type:
            l = Decimal(str(r["l"] or 0))
            types[r["milk_type"]] = {
                "entries": int(r["n"]), "litres": litres(l),
                "avg_fat": money(Decimal(str(r["fq"] or 0)) / l) if l > 0 else None,
                "avg_snf": money(Decimal(str(r["sq"] or 0)) / l) if l > 0 else None,
                "unfinalized": int(r["unfinal"] or 0),
                **({"amount": money(r["a"]),
                    "avg_rate": money(Decimal(str(r["a"] or 0)) / l) if l > 0 else None}
                   if show_money else {})}
        out = {"start": start, "end": end, "types": types, "show_money": show_money,
               "entries": sum(t["entries"] for t in types.values())}
        if vendor_id is not None and (end - start).days <= 31:
            rows = self._rows(
                "SELECT collection_date AS d, slot, milk_type, fat, snf, quantity, rate, amount, "
                "status FROM fat_snf_milk_collection WHERE user_id = %s "
                "AND collection_date BETWEEN %s AND %s" + f_sql
                + " ORDER BY collection_date DESC, slot LIMIT 62", [self.uid, start, end] + f_params)
            out["records"] = [{
                "date": r["d"], "slot": r["slot"], "milk_type": r["milk_type"],
                "fat": money(r["fat"]), "snf": money(r["snf"]), "litres": litres(r["quantity"]),
                **({"rate": money(r["rate"]), "amount": money(r["amount"])} if show_money else {}),
                "status": r["status"]} for r in rows]
        return out

    def fat_snf_rate(self, animal, fat, snf, on_date=None, vendor_id=None):
        """Rate the application would apply (customer fixed rate first, then
        the active chart; exact FAT/SNF match only)."""
        _check_choice(animal, ANIMALS)
        try:
            fat = Decimal(str(fat)).quantize(PAISE)
            snf = Decimal(str(snf)).quantize(PAISE)
        except Exception:
            raise ToolError("invalid_number")
        if not (Decimal("0") < fat <= Decimal("15")) or not (Decimal("0") < snf <= Decimal("15")):
            raise ToolError("invalid_number")
        on_date = on_date or self.today()
        cur = ReadOnlyCursor(self.backend.cursor())
        try:
            if vendor_id is not None:
                found = self.backend.resolve_fsn_rate(cur, self.uid, self._vid(vendor_id), animal,
                                                      fat, snf, on_date)
            else:
                found = self.backend.find_rate(cur, self.uid, animal, fat, snf, on_date)
        except self.backend.RateNotFound as e:
            return {"found": False, "reason": getattr(e, "code", None) or str(e.args[0] if e.args else ""),
                    "animal": animal, "fat": fat, "snf": snf, "date": on_date}
        finally:
            cur.close()
        return {"found": True, "rate": money(found["rate"]), "chart": found.get("chart_name"),
                "fixed": bool(found.get("fixed_rate")), "animal": animal, "fat": fat, "snf": snf,
                "date": on_date}

    # ----------------------------------------------------------------- rates
    def rates(self, on_date=None, vendor_id=None):
        self.require_owner()
        on_date = on_date or self.today()
        mode = self.calc_mode()
        defaults = {}
        for r in self._rows(
                "SELECT animal, rate, date_from FROM milk_rates WHERE user_id = %s "
                "AND date_from <= %s ORDER BY date_from DESC, id DESC LIMIT 50", (self.uid, on_date)):
            defaults.setdefault(r["animal"], {"rate": money(r["rate"]), "from": r["date_from"]})
        charts = [{"name": r["chart_name"], "milk_type": r["milk_type"], "from": r["effective_from"]}
                  for r in self._rows(
                      "SELECT chart_name, milk_type, effective_from FROM fat_snf_charts "
                      "WHERE user_id = %s AND status = 'active' ORDER BY effective_from DESC, id DESC "
                      "LIMIT 10", (self.uid,))]
        out = {"date": on_date, "mode": mode, "defaults": defaults, "charts": charts}
        if vendor_id is not None:
            vid = self._vid(vendor_id)
            general = {a: money(self.backend.vendor_rate(vid, a, on_date, self.uid) or 0)
                       for a in ANIMALS}
            fixed = self._one(
                "SELECT cow_rate, buffalo_rate, date_from FROM vendor_milk_rates WHERE user_id = %s "
                "AND vendor_id = %s AND calc_mode = 'fat_snf' AND date_from <= %s "
                "ORDER BY date_from DESC, id DESC LIMIT 1", (self.uid, vid, on_date))
            out["customer"] = {
                "vendor_id": vid, "name": self.vendor_name(vid), "general": general,
                "fat_snf_fixed": {a: (money(fixed.get(f"{a}_rate")) if fixed.get(f"{a}_rate") else None)
                                  for a in ANIMALS} if fixed else None}
        return out

    def food_sack_rates(self):
        rows = self._rows(
            "SELECT name, rate, date_from FROM food_sack_rates WHERE user_id = %s AND is_active = 1 "
            "ORDER BY name, date_from DESC LIMIT 50", (self.uid,))
        show_money = self.ctx.is_owner
        return {"items": [{"name": r["name"], "from": r["date_from"],
                           **({"rate": money(r["rate"])} if show_money else {})} for r in rows],
                "show_money": show_money}

    # ---------------------------------------------------------- staff, plan
    def staff_info(self):
        self.require_owner()
        row = self._one(
            "SELECT COUNT(*) AS n, COALESCE(SUM(is_active = 1),0) AS active, "
            "COALESCE(SUM(role = 'driver'),0) AS drivers, COALESCE(SUM(role = 'manager'),0) AS managers "
            "FROM staff WHERE owner_id = %s", (self.uid,))
        return {"total": int(row.get("n") or 0), "active": int(row.get("active") or 0),
                "drivers": int(row.get("drivers") or 0), "managers": int(row.get("managers") or 0)}

    def subscription(self):
        state = self.backend.subscription(self.uid) or {}
        return {"status": state.get("status"), "days_left": state.get("days_left"),
                "ends_at": state.get("ends_at_ist"), "trial_days_left": state.get("trial_days_left"),
                "trial_ends_at": state.get("trial_ends_at_ist"), "plan": state.get("plan_code")}

    # -------------------------------------------------------------- reports
    def day_summary(self, day):
        owner = self.ctx.is_owner
        out = {"date": day, "milk": self.milk_totals(day, day, with_amount=owner),
               "food": self.food_sacks(day, day), "customers": len(self.directory()),
               "pending": self.pending(day, day)}
        if owner:
            out["advance"] = self.advances(day, day, "advance")
            out["deduction"] = self.advances(day, day, "deduction")
        return out

    def period_summary(self, start, end):
        owner = self.ctx.is_owner
        out = {"start": start, "end": end, "milk": self.milk_totals(start, end, with_amount=owner),
               "food": self.food_sacks(start, end), "daily": self.milk_by_day(start, end)}
        if owner:
            out["advance"] = self.advances(start, end, "advance")
            out["deduction"] = self.advances(start, end, "deduction")
            out["statements"] = self.statements(start, end, limit=5)
        return out
