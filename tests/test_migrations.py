"""Migration safety: existing data preserved, orphans never deleted, re-runnable."""
import pytest

from conftest import HAVE_DB, ROOT, raw_conn

pytestmark = pytest.mark.skipif(not HAVE_DB, reason="needs TEST_MYSQL_HOST")

DB = "dairymitr_migration_test"


def load_original_schema(cur):
    sql = (ROOT / "schema.sql").read_text(encoding="utf-8")
    for chunk in sql.replace("\r\n", "\n").split(";\n"):
        body = "\n".join(l for l in chunk.splitlines()
                         if not l.strip().startswith("--")).strip().rstrip(";")
        if body:
            cur.execute(body)


@pytest.fixture()
def legacy_db():
    root = raw_conn(db=None)
    c = root.cursor()
    c.execute(f"DROP DATABASE IF EXISTS {DB}")
    c.execute(f"CREATE DATABASE {DB} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
    root.close()
    conn = raw_conn(db=DB)
    cur = conn.cursor()
    load_original_schema(cur)
    # Pre-existing production-shaped data (before migration 001)
    cur.execute("INSERT INTO users (id, email, password, is_verified) VALUES (1,'a@x','h',1)")
    cur.execute("INSERT INTO vendors (vendor_id, name, user_id, milk_type) VALUES (5,'V',1,'cow')")
    cur.execute("INSERT INTO milk_collection (vendor_id, user_id, date, slot, milk_type, quantity) "
                "VALUES (5,1,'2026-09-01','morning','cow',12.5)")
    cur.execute("INSERT INTO fat_snf_charts (id, user_id, chart_name, milk_type, effective_from) "
                "VALUES (1,1,'old','cow','2026-01-01')")
    cur.execute("INSERT INTO fat_snf_chart_values (chart_id, fat, snf, rate) VALUES (1,3.5,8.5,27)")
    cur.execute("INSERT INTO fat_snf_calculation_settings (user_id, calculation_mode) "
                "VALUES (1,'fat_snf')")
    # an orphan chart (owner no longer exists) must NOT be deleted
    cur.execute("INSERT INTO fat_snf_charts (id, user_id, chart_name, milk_type, effective_from) "
                "VALUES (2,999,'orphan','cow','2026-01-01')")
    yield conn
    conn.close()
    root = raw_conn(db=None)
    root.cursor().execute(f"DROP DATABASE IF EXISTS {DB}")
    root.close()


def counts(cur):
    out = {}
    for t in ("users", "vendors", "milk_collection", "fat_snf_charts", "fat_snf_chart_values",
              "fat_snf_calculation_settings", "advance_transactions", "food_sack"):
        cur.execute(f"SELECT COUNT(*) AS n FROM {t}")
        out[t] = cur.fetchone()["n"]
    return out


def test_migration_preserves_data_and_is_rerunnable(legacy_db):
    from migrations import runner
    cur = legacy_db.cursor()
    before = counts(cur)

    warnings = runner.run(legacy_db, out=lambda *_: None)
    assert any("fk_fsn_chart_user" in w and "orphan" in w for w in warnings)
    assert counts(cur) == before                                    # nothing deleted/added

    cur.execute("SELECT calculation_mode FROM fat_snf_calculation_settings WHERE user_id=1")
    assert cur.fetchone()["calculation_mode"] == "fat_snf"         # setting kept
    cur.execute("SELECT version, status FROM fat_snf_charts WHERE id=1")
    assert cur.fetchone() == {"version": 1, "status": "active"}
    cur.execute("SELECT chart_name FROM fat_snf_charts WHERE id=2")
    assert cur.fetchone()["chart_name"] == "orphan"

    # Re-running is a no-op; a re-run of the steps themselves (ledger row
    # removed, as after a crash mid-migration) is also safe.
    assert runner.pending_versions(legacy_db) == []
    cur.execute("DELETE FROM schema_migrations")
    runner.run(legacy_db, out=lambda *_: None)
    assert counts(cur) == before


def test_003_numbers_existing_staff_per_owner_and_keeps_rates(legacy_db):
    """Staff created before 003 (global ids 1..5 shared by two owners) get
    1..n per owner in creation order; ids and existing rates are untouched."""
    from migrations import runner
    cur = legacy_db.cursor()
    cur.execute("INSERT INTO users (id, email, password, is_verified) VALUES (2,'b@x','h',1)")
    for sid, owner in ((10, 1), (11, 1), (12, 2), (13, 1), (14, 2)):
        cur.execute("INSERT INTO staff (id, owner_id, name, email, password) "
                    "VALUES (%s,%s,'S',%s,'h')", (sid, owner, f"s{sid}@x"))
    cur.execute("INSERT INTO vendor_milk_rates (vendor_id, user_id, cow_rate, date_from) "
                "VALUES (5,1,40,'2026-01-01')")

    runner.run(legacy_db, out=lambda *_: None)

    cur.execute("SELECT id, owner_id, staff_no FROM staff ORDER BY id")
    assert [(r["id"], r["owner_id"], r["staff_no"]) for r in cur.fetchall()] == [
        (10, 1, 1), (11, 1, 2), (12, 2, 1), (13, 1, 3), (14, 2, 2)]
    cur.execute("SELECT calc_mode, cow_rate FROM vendor_milk_rates")
    assert cur.fetchone() == {"calc_mode": "general", "cow_rate": __import__("decimal").Decimal("40.00")}
    cur.execute("SELECT IS_NULLABLE FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() "
                "AND TABLE_NAME='fat_snf_milk_collection' AND COLUMN_NAME='chart_id'")
    assert cur.fetchone()["IS_NULLABLE"] == "YES"

    # a duplicate number for the same owner is refused by the unique index
    import MySQLdb
    with pytest.raises(MySQLdb.IntegrityError):
        cur.execute("INSERT INTO staff (owner_id, staff_no, name, email, password) "
                    "VALUES (1,1,'X','dup@x','h')")

    cur.execute("DELETE FROM schema_migrations")
    runner.run(legacy_db, out=lambda *_: None)                    # re-runnable
    cur.execute("SELECT COUNT(*) n FROM staff WHERE staff_no IS NULL")
    assert cur.fetchone()["n"] == 0
