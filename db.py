"""Database setup and transaction handling"""
import os
import sqlite3
from contextlib import contextmanager

#makes sure all money is stored as integer cents to avoid floating-point rounding errors
SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    balance INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0)
);
CREATE TABLE IF NOT EXISTS transfers (
    id INTEGER PRIMARY KEY,
    idempotency_key TEXT NOT NULL UNIQUE,
    from_id INTEGER NOT NULL REFERENCES accounts(id),
    to_id INTEGER NOT NULL REFERENCES accounts(id),
    amount INTEGER NOT NULL CHECK (amount > 0)
);
-- each transfer gets two entries, a debit (negative) and a credit (positive)
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY,
    transfer_id INTEGER NOT NULL REFERENCES transfers(id),
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    amount INTEGER NOT NULL
);
"""

@contextmanager
def transaction():
    """run a block of queries so that they all succeed or all fail"""
    conn = sqlite3.connect(os.getenv("LEDGER_DB", "ledger.db"), timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row  #lets us read columns by name
    conn.execute("PRAGMA foreign_keys = ON")  #SQLite has these off by default
    try:
        #IMMEDIATE takes the write lock up front which means that two requests can't both act on the same balance
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    """create the tables if they don't already exist"""
    conn = sqlite3.connect(os.getenv("LEDGER_DB", "ledger.db"))
    conn.executescript(SCHEMA)
    conn.close()