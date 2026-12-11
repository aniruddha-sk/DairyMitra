"""Customer Details / Milk Collection Details reports (Excel), customer-wise
fixed rates in the FAT/SNF system (with multi-customer selection) and
per-owner staff numbers. Real MySQL, like the other integration tests."""
import io
from datetime import date, timedelta
from decimal import Decimal as D

import pytest
from openpyxl import load_workbook

from conftest import (enable_fat_snf, login_owner, login_staff, make_owner, make_staff,
                      make_vendor, now_date_slot, q, reference_chart_payload)


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def add_staff(client, email, name="Driver"):
    r = client.post("/add_staff", data={"name": name, "email": email,
                                        "password": "Secret@123", "vehicle": "MH12"})
    assert r.status_code == 302, r.get_data(as_text=True)[:300]


def staff_rows(owner):
    return q("SELECT id, staff_no, name, is_active FROM staff WHERE owner_id=%s ORDER BY staff_no",
             (owner,))


def fsn_entry(client, vendor, fat="3.5", snf="8.5", litres="10", milk_type="cow", on=None,
              slot=None):
    d, s = now_date_slot()
    r = client.post("/api/fat_snf/entries", json={
        "vendor_id": vendor, "milk_type": milk_type, "fat": fat, "snf": snf, "litres": litres,
        "date": on or d, "slot": slot or s})
    assert r.status_code == 201, r.get_json()
    return r.get_json()["entry"]


def workbook(response):
    assert response.status_code == 200, response.get_data(as_text=True)[:300]
    assert response.mimetype == ("application/vnd.openxmlformats-officedocument."
                                 "spreadsheetml.sheet")
    return load_workbook(io.BytesIO(response.data))


# ======================================================================
# Staff IDs per owner
# ======================================================================
class TestStaffNumbers:
    def test_each_owner_has_own_sequence(self, client):
        abc = make_owner("abc@test.local")
        xyz = make_owner("xyz@test.local")
        login_owner(client, abc, "abc@test.local")
        for i in range(3):
            add_staff(client, f"abc{i}@test.local")
        login_owner(client, xyz, "xyz@test.local")
        for i in range(3):
            add_staff(client, f"xyz{i}@test.local")
        assert [r["staff_no"] for r in staff_rows(abc)] == [1, 2, 3]
        assert [r["staff_no"] for r in staff_rows(xyz)] == [1, 2, 3]

        page = client.get("/staff_list").get_data(as_text=True)
        assert "/edit_staff/1" in page and "/edit_staff/3" in page
        assert "abc0@test.local" not in page

    def test_actions_only_touch_own_staff(self, client):
        abc = make_owner("abc@test.local")
        xyz = make_owner("xyz@test.local")
        login_owner(client, abc, "abc@test.local")
        add_staff(client, "abc0@test.local", "Abc Driver")
        login_owner(client, xyz, "xyz@test.local")
        add_staff(client, "xyz0@test.local", "Xyz Driver")

        # XYZ's staff #1 is XYZ's own, never ABC's staff #1
        assert client.post("/disable_staff/1").status_code == 302
        assert staff_rows(xyz)[0]["is_active"] == 0
        assert staff_rows(abc)[0]["is_active"] == 1

        r = client.post("/edit_staff/1", data={"name": "Renamed", "email": "xyz0@test.local",
                                               "vehicle": ""})
        assert r.status_code == 302
        assert staff_rows(xyz)[0]["name"] == "Renamed"
        assert staff_rows(abc)[0]["name"] == "Abc Driver"

        assert "Abc Driver" not in client.get("/edit_staff/1").get_data(as_text=True)
        client.get("/edit_staff/2")          # not XYZ's: no change, redirect
        assert client.post("/delete_staff/2").status_code == 302
        assert len(staff_rows(abc)) == 1

        assert client.post("/delete_staff/1").status_code == 302
        assert staff_rows(xyz) == () or list(staff_rows(xyz)) == []
        assert len(staff_rows(abc)) == 1

    def test_number_continues_after_delete_of_middle(self, client):
        owner = make_owner()
        login_owner(client, owner)
        for i in range(3):
            add_staff(client, f"s{i}@test.local")
        client.post("/delete_staff/2")
        add_staff(client, "s3@test.local")
        assert [r["staff_no"] for r in staff_rows(owner)] == [1, 3, 4]

    def test_rows_without_number_are_numbered(self, client):
        owner = make_owner()
        other = make_owner("other@test.local")
        make_staff(other, "o@test.local")           # inserted without staff_no
        make_staff(owner, "a@test.local")
        make_staff(owner, "b@test.local")
        login_owner(client, owner)
        client.get("/staff_list")
        assert [r["staff_no"] for r in staff_rows(owner)] == [1, 2]
        login_owner(client, other, "other@test.local")
        client.get("/staff_list")
        assert [r["staff_no"] for r in staff_rows(other)] == [1]

    def test_staff_login_session_still_uses_global_id(self, client):
        owner = make_owner()
        sid = make_staff(owner)
        login_staff(client, owner, sid)
        assert client.get("/").status_code == 200


# ======================================================================
# Customer-wise rates: simple system (multi-select)
# ======================================================================
class TestSimpleCustomerRates:
    @pytest.fixture()
    def owner(self, client):
        uid = make_owner()
        for i in (1, 2, 3):
            make_vendor(uid, i, f"Farmer {i}", "both")
        login_owner(client, uid)
        return uid

    def test_multi_select_saves_every_customer(self, client, owner):
        r = client.post("/vendor_rate", data={"vendor_ids": ["1", "3"], "cow_rate": "41.50",
                                              "buffalo_rate": "", "date": "2026-01-01"})
        assert r.status_code == 302
        rows = q("SELECT vendor_id, cow_rate, buffalo_rate, calc_mode FROM vendor_milk_rates "
                 "ORDER BY vendor_id")
        assert [(r["vendor_id"], r["cow_rate"], r["buffalo_rate"], r["calc_mode"]) for r in rows] == [
            (1, D("41.50"), None, "general"), (3, D("41.50"), None, "general")]

    def test_same_date_updates_instead_of_duplicating(self, client, owner):
        client.post("/vendor_rate", data={"vendor_ids": ["1", "2"], "cow_rate": "40",
                                          "date": "2026-01-01"})
        client.post("/vendor_rate", data={"vendor_ids": ["1", "2"], "cow_rate": "42",
                                          "date": "2026-01-01"})
        rows = q("SELECT vendor_id, cow_rate FROM vendor_milk_rates ORDER BY vendor_id")
        assert [(r["vendor_id"], r["cow_rate"]) for r in rows] == [(1, D("42.00")), (2, D("42.00"))]

    def test_single_vendor_field_still_works(self, client, owner):
        client.post("/vendor_rate", data={"vendor_id": "2", "buffalo_rate": "55",
                                          "date": "2026-01-01"})
        assert q("SELECT vendor_id FROM vendor_milk_rates", one=True)["vendor_id"] == 2

    @pytest.mark.parametrize("data", [
        {"cow_rate": "40", "date": "2026-01-01"},                              # no customer
        {"vendor_ids": ["99"], "cow_rate": "40", "date": "2026-01-01"},        # not ours
        {"vendor_ids": ["1"], "date": "2026-01-01"},                           # no rate
        {"vendor_ids": ["1"], "cow_rate": "abc", "date": "2026-01-01"},        # bad rate
        {"vendor_ids": ["1"], "cow_rate": "40", "date": "nope"},               # bad date
    ])
    def test_validation(self, client, owner, data):
        assert client.post("/vendor_rate", data=data).status_code == 302
        assert q("SELECT COUNT(*) n FROM vendor_milk_rates", one=True)["n"] == 0

    def test_other_owners_customer_rejected(self, client, owner):
        other = make_owner("other@test.local")
        make_vendor(other, 50, "Other", "cow")
        client.post("/vendor_rate", data={"vendor_ids": ["50"], "cow_rate": "40",
                                          "date": "2026-01-01"})
        assert q("SELECT COUNT(*) n FROM vendor_milk_rates", one=True)["n"] == 0

    def test_rate_used_by_simple_calculation(self, client, owner, app):
        client.post("/vendor_rate", data={"vendor_ids": ["1"], "cow_rate": "44",
                                          "date": "2026-01-01"})
        q("INSERT INTO milk_rates (user_id, animal, rate, date_from) VALUES (%s,'cow',30,'2026-01-01')",
          (owner,))
        with app.app.test_request_context():
            app.g._rate_cache_by_user = {}
            assert app.get_vendor_rate(None, 1, "cow", date(2026, 2, 1), user_id=owner) == 44.0
            assert app.get_vendor_rate(None, 2, "cow", date(2026, 2, 1), user_id=owner) == 30.0

    def test_page_lists_only_simple_rates(self, client, owner):
        q("INSERT INTO vendor_milk_rates (vendor_id, user_id, cow_rate, date_from, calc_mode) "
          "VALUES (1,%s,77.77,'2026-01-01','fat_snf')", (owner,))
        page = client.get("/vendor_rate").get_data(as_text=True)
        assert "77.77" not in page
        assert 'name="vendor_ids"' in page


# ======================================================================
# Customer-wise rates: FAT/SNF system
# ======================================================================
class TestFatSnfCustomerRates:
    @pytest.fixture()
    def dairy(self, client):
        owner = make_owner()
        make_vendor(owner, 101, "प्रदीप जगदाळे", "cow")
        make_vendor(owner, 102, "सुनील पाटील", "cow")
        make_vendor(owner, 103, "राम शिंदे", "both")
        login_owner(client, owner)
        r = client.post("/api/fat_snf/charts", json=reference_chart_payload("cow"))
        assert r.status_code == 201
        enable_fat_snf(owner)
        return owner

    def set_rate(self, client, vendors, cow="", buffalo="", on="2026-01-01"):
        r = client.post("/vendor_rate", data={"vendor_ids": [str(v) for v in vendors],
                                              "cow_rate": cow, "buffalo_rate": buffalo,
                                              "date": on})
        assert r.status_code == 302

    def test_page_available_in_fat_snf_mode(self, client, dairy):
        r = client.get("/vendor_rate")
        assert r.status_code == 200
        assert 'name="vendor_ids"' in r.get_data(as_text=True)

    def test_fixed_rate_ignores_fat_snf(self, client, dairy):
        self.set_rate(client, [101, 103], cow="45")
        a = fsn_entry(client, 101, fat="3.5", snf="8.5", litres="10")
        b = fsn_entry(client, 101, fat="4.0", snf="8.7", litres="10", slot=None,
                      on=(date.fromisoformat(now_date_slot()[0]) - timedelta(days=1)).isoformat())
        c = fsn_entry(client, 102, fat="3.5", snf="8.5", litres="10")
        assert a["rate"] == "45.00" and a["amount"] == "450.00" and a["chart_id"] is None
        assert b["rate"] == "45.00"
        assert c["rate"] == "27.00" and c["chart_id"] is not None   # chart rate

    def test_fixed_rate_works_without_a_chart_cell(self, client, dairy):
        self.set_rate(client, [101], cow="45")
        # FAT 3.0 / SNF 8.1: valid cow milk but outside the chart (3.2-5.0 / 8.3-8.7)
        e = fsn_entry(client, 101, fat="3.0", snf="8.1")
        assert e["rate"] == "45.00"

    def test_rate_preview_and_update_use_fixed_rate(self, client, dairy):
        self.set_rate(client, [101], cow="45")
        d, _ = now_date_slot()
        r = client.get(f"/api/fat_snf/rate?vendor_id=101&milk_type=cow&fat=3.3&snf=8.4&date={d}&litres=2")
        assert r.get_json()["rate"] == "45.00" and r.get_json()["amount"] == "90.00"
        e = fsn_entry(client, 101)
        r = client.put(f"/api/fat_snf/entries/{e['id']}",
                       json={"fat": "3.3", "snf": "8.4", "litres": "12",
                             "updated_at": e["updated_at"]})
        assert r.status_code == 200, r.get_json()
        assert r.get_json()["entry"]["rate"] == "45.00"
        assert r.get_json()["entry"]["amount"] == "540.00"

    def test_existing_entries_repriced_and_restored(self, client, dairy):
        e = fsn_entry(client, 101, litres="10")
        assert e["rate"] == "27.00"
        self.set_rate(client, [101, 102], cow="50", on="2026-01-01")
        row = q("SELECT rate, amount, chart_id FROM fat_snf_milk_collection WHERE id=%s",
                (e["id"],), one=True)
        assert row["rate"] == D("50.00") and row["amount"] == D("500.00")
        assert row["chart_id"] is None

        rate_id = q("SELECT id FROM vendor_milk_rates WHERE vendor_id=101", one=True)["id"]
        client.post("/vendor_rate", data={"action": "delete", "rate_id": str(rate_id)})
        row = q("SELECT rate, amount, chart_id FROM fat_snf_milk_collection WHERE id=%s",
                (e["id"],), one=True)
        assert row["rate"] == D("27.00") and row["amount"] == D("270.00")
        assert row["chart_id"] is not None

    def test_entries_before_effective_date_untouched(self, client, dairy):
        e = fsn_entry(client, 101)
        future = (date.fromisoformat(now_date_slot()[0]) + timedelta(days=1)).isoformat()
        self.set_rate(client, [101], cow="50", on=future)
        assert q("SELECT rate FROM fat_snf_milk_collection WHERE id=%s", (e["id"],),
                 one=True)["rate"] == D("27.00")

    def test_empty_animal_rate_falls_back_to_chart(self, client, dairy):
        self.set_rate(client, [103], buffalo="60")      # cow left empty
        e = fsn_entry(client, 103, milk_type="cow")
        assert e["rate"] == "27.00"

    def test_simple_rates_do_not_change_fat_snf_prices(self, client, dairy):
        q("INSERT INTO vendor_milk_rates (vendor_id, user_id, cow_rate, date_from, calc_mode) "
          "VALUES (101,%s,99,'2026-01-01','general')", (dairy,))
        assert fsn_entry(client, 101)["rate"] == "27.00"

    def test_fat_snf_rates_do_not_change_simple_prices(self, client, dairy, app):
        self.set_rate(client, [101], cow="45")
        with app.app.test_request_context():
            app.g._rate_cache_by_user = {}
            assert app.get_vendor_rate(None, 101, "cow", date(2026, 2, 1), user_id=dairy) == 0

    def test_fixed_rate_reaches_calculation_and_receipt(self, client, dairy):
        self.set_rate(client, [101], cow="45")
        fsn_entry(client, 101, litres="10")
        d, _ = now_date_slot()
        page = client.get(f"/fat_snf/calculation?from_date={d}&to_date={d}").get_data(as_text=True)
        assert "450.00" in page or "450" in page


# ======================================================================
# Customer Details report
# ======================================================================
class TestCustomerDetailsReport:
    @pytest.fixture()
    def owner(self, client):
        uid = make_owner()
        q("INSERT INTO vendors (vendor_id, name, name_en, milk_type, phone, ifsc_code, account_no, "
          "bank_name, branch_name, user_id) VALUES "
          "(1234,'Ramesh Kumar','Ramesh Kumar','cow','09082428168','hdfc0001234','050100012345678',"
          "'HDFC Bank','Mumbai',%s),"
          "(6789,'प्रिया शर्मा','Priya Sharma','buffalo','7972533670','SBIN0001234','30012345678901',"
          "'SBI','Pune',%s),"
          "(7,'Solo',NULL,'both',NULL,NULL,NULL,NULL,NULL,%s)", (uid, uid, uid))
        other = make_owner("other@test.local")
        make_vendor(other, 1, "Not Mine", "cow")
        login_owner(client, uid)
        return uid

    def test_page(self, client, owner):
        r = client.get("/reports/customer-details")
        assert r.status_code == 200
        html = r.get_data(as_text=True)
        assert "Ramesh" in html and "HDFC Bank" in html and "Not Mine" not in html
        assert "/reports/customer-details/excel" in html

    def test_excel_columns_values_and_format(self, client, owner):
        wb = workbook(client.get("/reports/customer-details/excel"))
        ws = wb.worksheets[0]
        header = [c.value for c in ws[1]]
        assert header == ["Code", "First Name", "Last Name", "English Name", "Mobile", "Milk",
                          "Bank Name", "IFSC Code", "Account Number", "Branch"]
        rows = [[c.value for c in r] for r in ws.iter_rows(min_row=2)]
        assert rows[0] == [7, "Solo", None, None, None, "C/B", None, None, None, None]
        assert rows[1] == [1234, "Ramesh", "Kumar", "Ramesh Kumar", "09082428168", "C",
                           "HDFC Bank", "HDFC0001234", "050100012345678", "Mumbai"]
        assert rows[2] == [6789, "प्रिया", "शर्मा", "Priya Sharma", "7972533670", "B", "SBI",
                           "SBIN0001234", "30012345678901", "Pune"]
        assert len(rows) == 3                       # other owner's customer excluded
        for cell in (ws["A1"], ws["B2"], ws["I3"]):
            assert cell.font.name == "Times New Roman"
            assert cell.border.left.style == "thin" and cell.border.bottom.style == "thin"
        assert ws["A1"].font.bold and ws["A1"].alignment.horizontal == "center"
        assert ws["A2"].alignment.horizontal == "center"
        assert ws["B2"].alignment.horizontal == "left"
        assert ws["I2"].number_format == "@"        # account no. kept as text
        assert ws.column_dimensions["D"].width >= 20
        assert ws.freeze_panes == "A2"
        assert ws["A2"].fill.fill_type is None      # no colours

    def test_staff_cannot_open(self, client, owner):
        sid = make_staff(owner)
        login_staff(client, owner, sid)
        assert client.get("/reports/customer-details").status_code == 302
        assert client.get("/reports/customer-details/excel").status_code == 302

    def test_vendor_form_saves_bank_name_and_branch(self, client, owner):
        r = client.post("/add_vendor", data={"vendor_id": "55", "name": "New Farmer",
                                             "milk_type": "cow", "bank_name": "Bank of India",
                                             "branch_name": "Satara", "ifsc_code": "BKID0000001",
                                             "account_no": "001"})
        assert r.status_code == 302
        v = q("SELECT bank_name, branch_name, account_no FROM vendors WHERE vendor_id=55 "
              "AND user_id=%s", (owner,), one=True)
        assert (v["bank_name"], v["branch_name"], v["account_no"]) == ("Bank of India", "Satara", "001")
        r = client.post("/edit_vendor/55", data={"name": "New Farmer", "milk_type": "cow",
                                                 "bank_name": "BOI", "branch_name": "Wai"})
        v = q("SELECT bank_name, branch_name FROM vendors WHERE vendor_id=55 AND user_id=%s",
              (owner,), one=True)
        assert (v["bank_name"], v["branch_name"]) == ("BOI", "Wai")


# ======================================================================
# Milk Collection Details report
# ======================================================================
class TestMilkCollectionReport:
    def test_fat_snf_system(self, client):
        owner = make_owner()
        make_vendor(owner, 1234, "Ramesh", "cow")
        make_vendor(owner, 6789, "Priya", "cow")
        login_owner(client, owner)
        assert client.post("/api/fat_snf/charts",
                           json=reference_chart_payload("cow")).status_code == 201
        enable_fat_snf(owner)
        today = date.fromisoformat(now_date_slot()[0])
        y = (today - timedelta(days=1)).isoformat()
        stored = fsn_entry(client, 1234, fat="4.0", snf="8.7", litres="10", on=y,
                           slot="morning")["rate"]
        fsn_entry(client, 6789, fat="3.5", snf="8.5", litres="30", on=y, slot="evening")
        old = (today - timedelta(days=40)).isoformat()
        fsn_entry(client, 1234, fat="3.5", snf="8.5", litres="99", on=old, slot="morning")

        r = client.get(f"/reports/milk-collection-details?from_date={y}&to_date={today}")
        assert r.status_code == 200
        html = r.get_data(as_text=True)
        assert "3.63" in html          # avg FAT (4.0*10 + 3.5*30) / 40 = 3.625
        assert "8.55" in html          # avg SNF (8.7*10 + 8.5*30) / 40 = 8.55

        wb = workbook(client.get(
            f"/reports/milk-collection-details/excel?from_date={y}&to_date={today}"))
        ws = wb["Milk Collection Details"]
        assert [c.value for c in ws[1]] == ["Date", "Code", "Shift", "Type", "FAT", "SNF",
                                            "CLR", "Quantity", "Rate"]
        rows = [[c.value for c in r] for r in ws.iter_rows(min_row=2)]
        assert len(rows) == 2                        # 40-day-old entry excluded
        first = rows[0]
        assert first[0].date() == today - timedelta(days=1)
        assert first[1:4] == [1234, "M", "C"]
        assert (first[4], first[5], first[7]) == (4.0, 8.7, 10.0)
        assert first[6] == pytest.approx(30.0)       # 4 x (8.7 - 0.84 - 0.36)
        assert first[8] == pytest.approx(float(stored))   # the rate saved with the entry
        assert rows[1][1:4] == [6789, "E", "C"]
        assert ws["A2"].number_format == "DD/MM/YYYY"
        assert ws["E2"].number_format == "0.00" and ws["G2"].number_format == "0.0"
        assert ws["A2"].font.name == "Times New Roman"
        assert ws["H2"].alignment.horizontal == "right"

        summary = {r[0].value: r[1].value for r in wb["Summary"].iter_rows(min_row=2)}
        assert summary["Cow (C) Average FAT"] == pytest.approx(3.63)
        assert summary["Cow (C) Average SNF"] == pytest.approx(8.55)
        assert summary["Total Quantity"] == pytest.approx(40.0)
        assert summary["Milk System"] == "FAT/SNF"

    def test_simple_system(self, client, app):
        owner = make_owner()
        make_vendor(owner, 1234, "Ramesh", "cow")
        make_vendor(owner, 6789, "Priya", "buffalo")
        q("INSERT INTO milk_rates (user_id, animal, rate, date_from) VALUES "
          "(%s,'cow',35,'2025-01-01'),(%s,'buffalo',50,'2025-01-01')", (owner, owner))
        q("INSERT INTO vendor_milk_rates (vendor_id, user_id, buffalo_rate, date_from) "
          "VALUES (6789,%s,55,'2025-01-01')", (owner,))
        q("INSERT INTO milk_collection (vendor_id, user_id, date, slot, milk_type, quantity) VALUES "
          "(1234,%s,'2025-10-01','morning','cow',25.5),(6789,%s,'2025-05-13','evening','buffalo',18)",
          (owner, owner))
        login_owner(client, owner)
        r = client.get("/reports/milk-collection-details?from_date=2025-05-01&to_date=2025-10-31")
        assert r.status_code == 200
        assert "Average FAT" not in r.get_data(as_text=True)

        wb = workbook(client.get(
            "/reports/milk-collection-details/excel?from_date=2025-05-01&to_date=2025-10-31"))
        rows = [[c.value for c in r] for r in wb.worksheets[0].iter_rows(min_row=2)]
        assert rows[0][0].date() == date(2025, 5, 13)
        assert rows[0][1:] == [6789, "E", "B", None, None, None, 18.0, 55.0]
        assert rows[1][1:] == [1234, "M", "C", None, None, None, 25.5, 35.0]
        summary = {r[0].value: r[1].value for r in wb["Summary"].iter_rows(min_row=2)}
        assert "Cow (C) Average FAT" not in summary
        assert summary["Milk System"] == "Simple"

    def test_invalid_range_and_isolation(self, client):
        owner = make_owner()
        other = make_owner("other@test.local")
        make_vendor(other, 1, "Other", "cow")
        q("INSERT INTO milk_collection (vendor_id, user_id, date, slot, milk_type, quantity) "
          "VALUES (1,%s,'2025-10-01','morning','cow',5)", (other,))
        login_owner(client, owner)
        r = client.get("/reports/milk-collection-details/excel?from_date=2025-10-05&to_date=2025-10-01")
        assert r.status_code == 302
        wb = workbook(client.get(
            "/reports/milk-collection-details/excel?from_date=2025-10-01&to_date=2025-10-01"))
        assert wb.worksheets[0].max_row == 1          # header only

    def test_large_export_is_fast(self, client, app):
        import time
        owner = make_owner()
        login_owner(client, owner)
        rows = [{"date": date(2025, 1, 1) + timedelta(days=i % 365), "code": i % 500,
                 "slot": "morning", "milk_type": "cow", "fat": D("4.10"), "snf": D("8.60"),
                 "clr": D("29.6"), "quantity": D("12.50"), "rate": D("38.20")}
                for i in range(100000)]
        start = time.time()
        out = app.build_xlsx([("Milk Collection Details", app.MILK_DETAIL_COLUMNS,
                               ([e["date"], e["code"], "M", "C", e["fat"], e["snf"], e["clr"],
                                 e["quantity"], e["rate"]] for e in rows))])
        elapsed = time.time() - start
        assert elapsed < 20, elapsed
        wb = load_workbook(out, read_only=True)
        assert wb.worksheets[0].max_row == 100001


class TestExcelHelpers:
    def test_name_split_and_clr(self, app):
        assert app.split_customer_name("Ramesh Kumar") == ("Ramesh", "Kumar")
        assert app.split_customer_name("Ramesh Suresh Patil") == ("Ramesh Suresh", "Patil")
        assert app.split_customer_name("  Solo ") == ("Solo", "")
        assert app.split_customer_name(None) == ("", "")
        assert app.clr_from_fat_snf(D("4.2"), D("8.7")) == D("29.8")
        assert app.clr_from_fat_snf(None, D("8.7")) is None

    def test_special_characters_survive(self, app):
        out = app.build_xlsx([("A/B: test", [("Text", 10, "text")],
                               [["<&\"> \x01ok"], ["मराठी"]])])
        ws = load_workbook(out).worksheets[0]
        assert ws["A2"].value == '<&"> ok' and ws["A3"].value == "मराठी"
