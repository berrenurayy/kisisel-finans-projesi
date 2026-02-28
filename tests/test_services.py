from datetime import date

import pytest

import db
import services


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_finance.db"
    monkeypatch.setenv("FINANCE_DB_PATH", str(db_path))
    db.init_db()
    return db_path


def create_user(username="user1", password="secret12"):
    ok, _ = services.register_user(username, password)
    assert ok
    user = services.authenticate_user(username, password)
    assert user is not None
    return user


def test_normalize_month_valid():
    assert services.normalize_month("2026-02") == "2026-02"


def test_normalize_month_invalid():
    assert services.normalize_month("2026-13") is None


def test_register_and_authenticate(isolated_db):
    ok, _ = services.register_user("berre", "password1")
    assert ok
    user = services.authenticate_user("berre", "password1")
    assert user["username"] == "berre"


def test_register_duplicate_user_fails(isolated_db):
    ok1, _ = services.register_user("berre", "password1")
    ok2, _ = services.register_user("berre", "password1")
    assert ok1 is True
    assert ok2 is False


def test_user_isolation_in_transactions(isolated_db):
    u1 = create_user("u1", "password1")
    u2 = create_user("u2", "password2")
    services.add_transaction(u1["id"], "2026-02-01", "Gelir", "Maas", 1000, "")
    services.add_transaction(u2["id"], "2026-02-01", "Gelir", "Maas", 2000, "")

    df1 = services.fetch_user_transactions(u1["id"])
    df2 = services.fetch_user_transactions(u2["id"])
    assert len(df1) == 1
    assert len(df2) == 1
    assert float(df1.iloc[0]["amount"]) == 1000
    assert float(df2.iloc[0]["amount"]) == 2000


def test_budget_upsert(isolated_db):
    user = create_user()
    services.upsert_budget(user["id"], "2026-02", "Market", 2000)
    services.upsert_budget(user["id"], "2026-02", "Market", 2500)
    df = services.fetch_monthly_budgets(user["id"], "2026-02")
    assert len(df) == 1
    assert float(df.iloc[0]["limit_amount"]) == 2500


def test_recurring_generates_once_per_month(isolated_db):
    user = create_user()
    services.add_recurring_transaction(
        user_id=user["id"],
        trans_type="Gider",
        category="Kira",
        amount=10000,
        note="ev",
        day_of_month=5,
        start_date=date(2026, 1, 1),
        end_date=None,
    )

    first_run = services.process_recurring_transactions(user["id"], date(2026, 2, 10))
    second_run = services.process_recurring_transactions(user["id"], date(2026, 2, 20))
    df = services.fetch_user_transactions(user["id"])

    assert first_run == 1
    assert second_run == 0
    assert len(df) == 1


def test_savings_goal_and_progress(isolated_db):
    user = create_user()
    services.upsert_savings_goal(user["id"], "2026-02", 5000)
    services.add_transaction(user["id"], "2026-02-01", "Gelir", "Maas", 7000, "")
    services.add_transaction(user["id"], "2026-02-02", "Gider", "Kira", 1500, "")
    df = services.fetch_user_transactions(user["id"])

    target = services.fetch_savings_goal(user["id"], "2026-02")
    _, _, net = services.month_savings(df, "2026-02")

    assert target == 5000
    assert net == 5500


def test_days_left_for_month(isolated_db):
    left = services.days_left_for_month("2026-02", date(2026, 2, 10))
    assert left == 19


def test_pdf_report_bytes(isolated_db):
    user = create_user("u_pdf", "password3")
    services.add_transaction(user["id"], "2026-02-01", "Gelir", "Maas", 10000, "")
    df = services.fetch_user_transactions(user["id"])
    budgets = services.fetch_monthly_budgets(user["id"], "2026-02")
    pdf = services.create_monthly_pdf_report("u_pdf", "2026-02", df, budgets, 5000)

    assert isinstance(pdf, (bytes, bytearray))
    assert len(pdf) > 100


def test_filtered_transactions_by_type_and_amount(isolated_db):
    user = create_user("u_filter", "password4")
    services.add_transaction(user["id"], "2026-02-01", "Gelir", "Maas", 10000, "")
    services.add_transaction(user["id"], "2026-02-02", "Gider", "Market", 800, "")

    df = services.fetch_filtered_transactions(
        user_id=user["id"],
        start_date=date(2026, 2, 1),
        end_date=date(2026, 2, 28),
        selected_types=["Gider"],
        selected_categories=[],
        min_amount=500,
        max_amount=1000,
    )

    assert len(df) == 1
    assert df.iloc[0]["trans_type"] == "Gider"
