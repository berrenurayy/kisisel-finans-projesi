import os
import sqlite3
from contextlib import contextmanager


DEFAULT_DB_NAME = "finance.db"


def get_db_path() -> str:
    return os.getenv("FINANCE_DB_PATH", DEFAULT_DB_NAME)


@contextmanager
def get_connection():
    conn = sqlite3.connect(get_db_path(), check_same_thread=False)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        yield conn
    finally:
        conn.close()


def table_columns(conn: sqlite3.Connection, table_name: str):
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return [row[1] for row in rows]


def init_db():
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                trans_date TEXT NOT NULL,
                trans_type TEXT NOT NULL CHECK(trans_type IN ('Gelir', 'Gider')),
                category TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount >= 0),
                note TEXT,
                recurring_id INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                budget_month TEXT NOT NULL,
                category TEXT NOT NULL,
                limit_amount REAL NOT NULL CHECK(limit_amount >= 0),
                UNIQUE(user_id, budget_month, category),
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS recurring_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                trans_type TEXT NOT NULL CHECK(trans_type IN ('Gelir', 'Gider')),
                category TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                note TEXT,
                day_of_month INTEGER NOT NULL CHECK(day_of_month BETWEEN 1 AND 31),
                start_date TEXT NOT NULL,
                end_date TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                last_run_month TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS savings_goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                goal_month TEXT NOT NULL,
                target_amount REAL NOT NULL CHECK(target_amount >= 0),
                UNIQUE(user_id, goal_month),
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )

        # Lightweight migration support for older schema versions.
        tx_cols = table_columns(conn, "transactions")
        if "user_id" not in tx_cols:
            conn.execute("ALTER TABLE transactions ADD COLUMN user_id INTEGER")
        if "recurring_id" not in tx_cols:
            conn.execute("ALTER TABLE transactions ADD COLUMN recurring_id INTEGER")

        budget_cols = table_columns(conn, "budgets")
        if "user_id" not in budget_cols:
            conn.execute("ALTER TABLE budgets ADD COLUMN user_id INTEGER")

        recurring_cols = table_columns(conn, "recurring_transactions")
        if recurring_cols and "user_id" not in recurring_cols:
            conn.execute("ALTER TABLE recurring_transactions ADD COLUMN user_id INTEGER")

        goal_cols = table_columns(conn, "savings_goals")
        if goal_cols and "user_id" not in goal_cols:
            conn.execute("ALTER TABLE savings_goals ADD COLUMN user_id INTEGER")

        conn.commit()
