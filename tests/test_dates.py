"""Central date rules: no future-dated business records, valid From/To ranges,
India (Asia/Kolkata) business date.

The first block runs without a database ("today" is pinned to 11 Dec 2026,
the example from the calendar specification). The integration block posts
future dates straight to the endpoints, the way a modified page or a direct
API call would, and checks nothing reaches MySQL.
"""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from conftest import HAVE_DB, login_owner, make_owner, make_vendor, q

import app as app_module

TODAY = date(2026, 12, 11)
FUTURE_MSG = "Future dates are not allowed. Please select today or a previous date."


@pytest.fixture()
def pinned_today(monkeypatch):
    monkeypatch.setattr(app_module, "today_ist", lambda now=None: TODAY)
    return TODAY


# ----------------------------------------------------------------------
# unit: helpers (no database)
# ----------------------------------------------------------------------
class TestBusinessDate:
    def test_today_is_india_date_not_utc(self):
        # 20:00 UTC on 10 Dec is already 01:30 on 11 Dec in India.
        late_utc = datetime(2026, 12, 10, 20, 0, tzinfo=ZoneInfo("UTC"))
        assert app_module.today_ist(late_utc) == date(2026, 12, 11)

    def test_today_and_past_allowed_future_refused(self, pinned_today):
        assert app_module.ensure_not_future(date(2026, 12, 11)) == date(2026, 12, 11)
        assert app_module.ensure_not_future(date(2026, 12, 10)) == date(2026, 12, 10)
        for d in (date(2026, 12, 12), date(2026, 12, 13)):
            with pytest.raises(app_module.ValidationError) as e:
                app_module.ensure_not_future(d)
            assert e.value.message == FUTURE_MSG and e.value.field == "date"

    def test_parse_past_date(self, pinned_today):
        assert app_module.parse_past_date("2026-12-11") == TODAY
        with pytest.raises(app_module.ValidationError):
            app_module.parse_past_date("2026-12-12")
        with pytest.raises(app_module.ValidationError):
            app_module.parse_past_date("12-12-2026")          # only ISO reaches the server

    def test_leap_years(self):
        assert app_module.parse_date("2028-02-29") == date(2028, 2, 29)
        assert app_module.parse_date("2024-02-29") == date(2024, 2, 29)
        for bad in ("2026-02-29", "2100-02-29", "2026-04-31", "2026-13-01"):
            with pytest.raises(app_module.ValidationError):
                app_module.parse_date(bad)


class TestDateRange:
    def test_valid_range(self, pinned_today):
        assert app_module.parse_date_range("2026-12-01", "2026-12-11") == (
            date(2026, 12, 1), TODAY)
        assert app_module.parse_date_range("2026-12-11", "2026-12-11") == (TODAY, TODAY)

    @pytest.mark.parametrize("start,end,field,message", [
        ("2026-12-12", "2026-12-15", "from_date", "From Date cannot be in the future."),
        ("2026-12-01", "2026-12-12", "to_date", "To Date cannot be in the future."),
    ])
    def test_future_range_refused(self, pinned_today, start, end, field, message):
        with pytest.raises(app_module.ValidationError) as e:
            app_module.parse_date_range(start, end)
        assert e.value.field == field and e.value.message == message

    def test_to_before_from_refused(self, pinned_today):
        with pytest.raises(app_module.ValidationError) as e:
            app_module.parse_date_range("2026-12-10", "2026-12-05")
        assert e.value.field == "from_date"

    def test_allow_future_opt_out(self, pinned_today):
        assert app_module.parse_date_range("2026-12-01", "2026-12-31", allow_future=True)[1] == \
            date(2026, 12, 31)


class TestAdvanceDate:
    def test_advance_dates(self, pinned_today):
        assert app_module._parse_advance_date("2026-12-11") == TODAY
        assert app_module._parse_advance_date("2026-12-10") == date(2026, 12, 10)
        assert app_module._parse_advance_date("") == TODAY
        with pytest.raises(ValueError) as e:
            app_module._parse_advance_date("2026-12-12")
        assert str(e.value) == FUTURE_MSG
        with pytest.raises(ValueError):
            app_module._parse_advance_date("2026-02-30")


class TestMilkCollectionPageDate:
    """?date= on the milk collection page: past kept, future/invalid -> today."""

    @pytest.mark.parametrize("given,expected", [
        ("2026-12-11", "2026-12-11"),
        ("2026-12-01", "2026-12-01"),
        ("2026-12-12", "2026-12-11"),
        ("2027-01-01", "2026-12-11"),
        ("not-a-date", "2026-12-11"),
        ("", "2026-12-11"),
    ])
    def test_page_date(self, pinned_today, given, expected):
        with app_module.app.test_request_context(f"/milk_collection?date={given}&slot=morning"):
            d, slot = app_module._get_date_slot_from_request(app_module.request)
        assert d == expected and slot == "morning"


class TestFrontendWiring:
    """Rate effective dates may be scheduled ahead; everything else is capped."""

    def test_rate_forms_allow_future_dates(self):
        root = app_module.app.root_path
        for rel in ("templates/rates/milk_rate.html", "templates/rates/vendor_rate.html",
                    "templates/rates/food_sack_rate.html", "templates/fat_snf/chart_editor.html"):
            with open(f"{root}/{rel}", encoding="utf-8") as fh:
                assert "data-allow-future" in fh.read(), rel

    def test_calendar_script_and_styles_loaded_on_every_layout(self):
        root = app_module.app.root_path
        for rel in ("templates/base.html", "templates/customer/customer_base.html"):
            with open(f"{root}/{rel}", encoding="utf-8") as fh:
                html = fh.read()
            assert "js/dp-date.js" in html and "css/dairypro.css" in html, rel


# ----------------------------------------------------------------------
# integration: endpoints refuse future dates (needs TEST_MYSQL_HOST)
# ----------------------------------------------------------------------
def _tomorrow():
    return (app_module.today_ist() + timedelta(days=1)).isoformat()


def _yesterday():
    return (app_module.today_ist() - timedelta(days=1)).isoformat()


@pytest.fixture()
def owner(client):
    uid = make_owner()
    make_vendor(uid, 1, "Ramesh", "both")
    login_owner(client, uid)
    return uid


@pytest.mark.skipif(not HAVE_DB, reason="integration tests need TEST_MYSQL_HOST")
class TestEndpointsRefuseFutureDates:
    def test_milk_entry(self, client, owner):
        r = client.post("/submit_milk_ajax", json={"vendor_id": 1, "milk_type": "cow",
                                                   "quantity": "5", "date": _tomorrow(),
                                                   "slot": "morning"})
        assert r.status_code == 400
        assert q("SELECT COUNT(*) n FROM milk_collection", one=True)["n"] == 0

    def test_milk_entry_yesterday_allowed(self, client, owner):
        r = client.post("/submit_milk_ajax", json={"vendor_id": 1, "milk_type": "buffalo",
                                                   "quantity": "5", "date": _yesterday(),
                                                   "slot": "evening", "force_save": True})
        assert r.status_code == 200 and r.get_json()["saved"] is True

    def test_bulk_milk(self, client, owner):
        r = client.post("/submit_bulk_milk_ajax", json={"vendors": [
            {"vendor_id": 1, "milk_type": "cow", "quantity": "5", "date": _tomorrow(),
             "slot": "morning"}]})
        assert r.get_json()["skipped"]
        assert q("SELECT COUNT(*) n FROM milk_collection", one=True)["n"] == 0

    def test_food_sack(self, client, owner):
        sack = q("INSERT INTO food_sack_rates (user_id, name, rate, date_from) "
                 "VALUES (%s,'Feed',100,%s)", (owner, _yesterday()))
        r = client.post("/submit_food_sack_ajax", json={"vendor_id": 1, "quantity": 1,
                                                        "sack_id": sack, "date": _tomorrow()})
        assert r.status_code == 400
        assert q("SELECT COUNT(*) n FROM food_sack", one=True)["n"] == 0

    def test_advance_add_deduct_edit(self, client, owner):
        r = client.post("/advance/add", json={"vendor_id": 1, "amount": "500",
                                              "date": _tomorrow()})
        assert r.status_code == 400
        assert q("SELECT COUNT(*) n FROM advance_transactions", one=True)["n"] == 0

        assert client.post("/advance/add", json={"vendor_id": 1, "amount": "500",
                                                 "date": _yesterday()}).status_code == 200
        r = client.post("/advance/deduct", json={"vendor_id": 1, "amount": "100",
                                                 "date": _tomorrow()})
        assert r.status_code == 400 and r.get_json()["message"] == FUTURE_MSG
        assert q("SELECT COUNT(*) n FROM advance_transactions", one=True)["n"] == 1

        tx = q("SELECT id, transaction_date FROM advance_transactions", one=True)
        r = client.post(f"/advance/edit/{tx['id']}", json={"amount": "500", "date": _tomorrow()})
        assert r.status_code == 400
        assert q("SELECT transaction_date FROM advance_transactions", one=True)[
            "transaction_date"] == tx["transaction_date"]

    def test_bulk_edit_range_reaching_future(self, client, owner):
        t = _tomorrow()
        client.post("/update_entries", data={
            "vendor_id": 1, "from_date": _yesterday(), "to_date": t,
            f"cow_morning_{t}": "7", f"cow_evening_{t}": "0"})
        assert q("SELECT COUNT(*) n FROM milk_collection WHERE date=%s", (t,), one=True)["n"] == 0

    def test_report_range_in_future(self, client, owner):
        with client.session_transaction() as s:
            s["lang"] = "en"
        r = client.post("/receipt_all_vendors", data={"from_date": _yesterday(),
                                                      "to_date": _tomorrow()},
                        follow_redirects=True)
        assert "To Date cannot be in the future." in r.get_data(as_text=True)

    def test_rates_may_still_be_scheduled_ahead(self, client, owner):
        r = client.post("/vendor_rate", data={"vendor_ids": "1", "cow_rate": "50",
                                              "date": _tomorrow()})
        assert r.status_code == 302
