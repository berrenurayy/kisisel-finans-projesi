import calendar
import hashlib
import logging
import os
from datetime import date
from io import BytesIO

import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from db import get_connection


logger = logging.getLogger(__name__)

DEFAULT_CATEGORIES = {
    "Gelir": ["Maas", "Freelance", "Yatirim", "Prim", "Diger"],
    "Gider": ["Market", "Ulasim", "Fatura", "Kira", "Saglik", "Eglence", "Abonelik", "Diger"],
}


def normalize_month(month_text):
    if len(month_text) == 7 and month_text[4] == "-" and month_text[:4].isdigit() and month_text[5:].isdigit():
        year = int(month_text[:4])
        month = int(month_text[5:])
        if 1 <= month <= 12:
            return month_text
    return None


def hash_password(password, salt=None):
    raw_salt = salt or os.urandom(16)
    hashed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), raw_salt, 120_000)
    return f"{raw_salt.hex()}${hashed.hex()}"


def verify_password(password, stored_hash):
    parts = stored_hash.split("$")
    if len(parts) != 2:
        return False
    salt = bytes.fromhex(parts[0])
    return hash_password(password, salt) == stored_hash


def register_user(username, password):
    user = username.strip().lower()
    if len(user) < 3:
        return False, "Kullanici adi en az 3 karakter olmali."
    if len(password) < 6:
        return False, "Sifre en az 6 karakter olmali."

    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (user, hash_password(password)),
            )
            conn.commit()
        return True, "Kayit basarili."
    except Exception as exc:
        logger.exception("register_user failed: %s", exc)
        return False, "Kayit sirasinda hata olustu veya kullanici adi zaten mevcut."


def authenticate_user(username, password):
    user = username.strip().lower()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (user,),
        ).fetchone()

    if not row:
        return None
    if not verify_password(password, row[2]):
        return None
    return {"id": row[0], "username": row[1]}


def add_transaction(user_id, trans_date, trans_type, category, amount, note, recurring_id=None):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO transactions (user_id, trans_date, trans_type, category, amount, note, recurring_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, trans_date, trans_type, category, amount, note, recurring_id),
        )
        conn.commit()


def delete_transaction(user_id, transaction_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM transactions WHERE id = ? AND user_id = ?", (transaction_id, user_id))
        conn.commit()


def fetch_user_transactions(user_id):
    with get_connection() as conn:
        return pd.read_sql_query(
            """
            SELECT id, trans_date, trans_type, category, amount, COALESCE(note, '') AS note
            FROM transactions
            WHERE user_id = ?
            ORDER BY trans_date DESC, id DESC
            """,
            conn,
            params=(user_id,),
        )


def fetch_filtered_transactions(user_id, start_date, end_date, selected_types, selected_categories, min_amount, max_amount):
    query = """
        SELECT id, trans_date, trans_type, category, amount, COALESCE(note, '') AS note
        FROM transactions
        WHERE user_id = ?
          AND trans_date BETWEEN ? AND ?
          AND amount >= ?
          AND amount <= ?
    """
    params = [user_id, str(start_date), str(end_date), float(min_amount), float(max_amount)]

    if selected_types:
        placeholders = ", ".join(["?"] * len(selected_types))
        query += f" AND trans_type IN ({placeholders})"
        params.extend(selected_types)

    if selected_categories:
        placeholders = ", ".join(["?"] * len(selected_categories))
        query += f" AND category IN ({placeholders})"
        params.extend(selected_categories)

    query += " ORDER BY trans_date DESC, id DESC"
    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)


def compute_totals(df):
    if df.empty:
        return 0.0, 0.0, 0.0
    income = float(df.loc[df["trans_type"] == "Gelir", "amount"].sum())
    expense = float(df.loc[df["trans_type"] == "Gider", "amount"].sum())
    return income, expense, income - expense


def upsert_budget(user_id, budget_month, category, limit_amount):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO budgets (user_id, budget_month, category, limit_amount)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, budget_month, category)
            DO UPDATE SET limit_amount = excluded.limit_amount
            """,
            (user_id, budget_month, category, limit_amount),
        )
        conn.commit()


def fetch_monthly_budgets(user_id, budget_month):
    with get_connection() as conn:
        return pd.read_sql_query(
            """
            SELECT category, limit_amount
            FROM budgets
            WHERE user_id = ? AND budget_month = ?
            ORDER BY category
            """,
            conn,
            params=(user_id, budget_month),
        )


def add_recurring_transaction(user_id, trans_type, category, amount, note, day_of_month, start_date, end_date):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO recurring_transactions
            (user_id, trans_type, category, amount, note, day_of_month, start_date, end_date, is_active, last_run_month)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, NULL)
            """,
            (user_id, trans_type, category, amount, note, day_of_month, str(start_date), str(end_date) if end_date else None),
        )
        conn.commit()


def fetch_recurring_transactions(user_id):
    with get_connection() as conn:
        return pd.read_sql_query(
            """
            SELECT id, trans_type, category, amount, day_of_month, start_date,
                   COALESCE(end_date, '') AS end_date, COALESCE(note, '') AS note,
                   is_active, COALESCE(last_run_month, '') AS last_run_month
            FROM recurring_transactions
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            conn,
            params=(user_id,),
        )


def delete_recurring_transaction(user_id, recurring_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM recurring_transactions WHERE id = ? AND user_id = ?", (recurring_id, user_id))
        conn.commit()


def process_recurring_transactions(user_id, today):
    current_month = today.strftime("%Y-%m")
    inserted_count = 0

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, trans_type, category, amount, COALESCE(note, ''), day_of_month,
                   start_date, end_date, COALESCE(last_run_month, '')
            FROM recurring_transactions
            WHERE user_id = ? AND is_active = 1
            """,
            (user_id,),
        ).fetchall()

        for row in rows:
            recurring_id, trans_type, category, amount, note, day_of_month, start_date, end_date, last_run_month = row

            if last_run_month == current_month:
                continue

            start_dt = date.fromisoformat(start_date)
            end_dt = date.fromisoformat(end_date) if end_date else None
            month_last_day = calendar.monthrange(today.year, today.month)[1]
            trans_dt = date(today.year, today.month, min(day_of_month, month_last_day))

            if trans_dt < start_dt:
                continue
            if end_dt and trans_dt > end_dt:
                continue

            auto_note = f"Otomatik: {note}" if note else "Otomatik tekrarlayan islem"
            conn.execute(
                """
                INSERT INTO transactions (user_id, trans_date, trans_type, category, amount, note, recurring_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, str(trans_dt), trans_type, category, amount, auto_note, recurring_id),
            )
            conn.execute(
                "UPDATE recurring_transactions SET last_run_month = ? WHERE id = ?",
                (current_month, recurring_id),
            )
            inserted_count += 1

        conn.commit()

    return inserted_count


def upsert_savings_goal(user_id, goal_month, target_amount):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO savings_goals (user_id, goal_month, target_amount)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, goal_month)
            DO UPDATE SET target_amount = excluded.target_amount
            """,
            (user_id, goal_month, target_amount),
        )
        conn.commit()


def fetch_savings_goal(user_id, goal_month):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT target_amount FROM savings_goals WHERE user_id = ? AND goal_month = ?",
            (user_id, goal_month),
        ).fetchone()
    return float(row[0]) if row else None


def month_savings(df, month_value):
    monthly = df[df["trans_date"].str.startswith(month_value)]
    income = float(monthly.loc[monthly["trans_type"] == "Gelir", "amount"].sum()) if not monthly.empty else 0.0
    expense = float(monthly.loc[monthly["trans_type"] == "Gider", "amount"].sum()) if not monthly.empty else 0.0
    return income, expense, income - expense


def days_left_for_month(month_value, today):
    year = int(month_value[:4])
    month = int(month_value[5:])
    month_start = date(year, month, 1)
    month_end = date(year, month, calendar.monthrange(year, month)[1])

    if today < month_start:
        return (month_end - month_start).days + 1
    if today > month_end:
        return 0
    return (month_end - today).days + 1


def create_monthly_pdf_report(username, month_value, df, budgets_df, goal_amount):
    buf = BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    income, expense, net = month_savings(df, month_value)
    y = height - 50

    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(40, y, "Kisisel Finans Aylik Rapor")
    y -= 24
    pdf.setFont("Helvetica", 11)
    pdf.drawString(40, y, f"Kullanici: {username}")
    y -= 16
    pdf.drawString(40, y, f"Ay: {month_value}")
    y -= 24

    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(40, y, "Ozet")
    y -= 18
    pdf.setFont("Helvetica", 11)
    pdf.drawString(50, y, f"Toplam Gelir: TL {income:,.2f}")
    y -= 14
    pdf.drawString(50, y, f"Toplam Gider: TL {expense:,.2f}")
    y -= 14
    pdf.drawString(50, y, f"Net Tasarruf: TL {net:,.2f}")
    y -= 20

    if goal_amount is not None:
        pct = (net / goal_amount * 100) if goal_amount > 0 else 0
        pdf.drawString(50, y, f"Tasarruf Hedefi: TL {goal_amount:,.2f} (Gerceklesme %{pct:.1f})")
        y -= 20

    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(40, y, "Butce Durumu")
    y -= 18
    pdf.setFont("Helvetica", 10)

    if budgets_df.empty:
        pdf.drawString(50, y, "Bu ay icin tanimli butce yok.")
        y -= 14
    else:
        month_expense = df[(df["trans_type"] == "Gider") & (df["trans_date"].str.startswith(month_value))]
        spent_df = month_expense.groupby("category", as_index=False)["amount"].sum().rename(columns={"amount": "spent"})
        status_df = budgets_df.merge(spent_df, on="category", how="left").fillna({"spent": 0.0})
        for _, row in status_df.iterrows():
            if y < 70:
                pdf.showPage()
                y = height - 50
                pdf.setFont("Helvetica", 10)
            pdf.drawString(50, y, f"{row['category']}: Harcama TL {row['spent']:,.2f} / Limit TL {row['limit_amount']:,.2f}")
            y -= 13

    pdf.showPage()
    pdf.save()
    buf.seek(0)
    return buf.getvalue()
