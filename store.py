# store.py — единая схема БД и подключение. Остальные модули только используют.
import os, sqlite3

DB = os.environ.get("SKP_DB", "catalog.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS component(
  id INTEGER PRIMARY KEY, code TEXT UNIQUE, vendor TEXT, pn TEXT, name TEXT,
  type TEXT, price REAL, currency TEXT, short TEXT, attrs TEXT);
CREATE INDEX IF NOT EXISTS ix_type ON component(type);
CREATE TABLE IF NOT EXISTS spec(
  id INTEGER PRIMARY KEY, code TEXT, name TEXT, items TEXT, meta TEXT,
  totals TEXT, rate_date TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS otp(
  id INTEGER PRIMARY KEY, email TEXT, code_hash TEXT, expires_at TEXT,
  attempts INT DEFAULT 0, used INT DEFAULT 0, sent_at TEXT);
CREATE TABLE IF NOT EXISTS session(
  token TEXT PRIMARY KEY, email TEXT, expires_at TEXT);
CREATE TABLE IF NOT EXISTS cbr_rate(
  rate_date TEXT, code TEXT, value REAL, fetched_at TEXT,
  PRIMARY KEY(rate_date, code));
"""

def con():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c