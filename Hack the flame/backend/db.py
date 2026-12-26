import os
from pathlib import Path
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS watches(
  id SERIAL PRIMARY KEY, type TEXT NOT NULL, query_or_url TEXT NOT NULL,
  frequency INT NOT NULL, last_checked TIMESTAMPTZ, last_text TEXT, last_error TEXT);
CREATE TABLE IF NOT EXISTS results(
  watch_id INT REFERENCES watches ON DELETE CASCADE, canonical_url TEXT,
  content_hash TEXT, first_seen TIMESTAMPTZ DEFAULT now(),
  PRIMARY KEY(watch_id, canonical_url));
CREATE TABLE IF NOT EXISTS alerts(
  id SERIAL PRIMARY KEY, watch_id INT REFERENCES watches ON DELETE CASCADE,
  source_url TEXT, summary TEXT, created_at TIMESTAMPTZ DEFAULT now(),
  read_status BOOLEAN DEFAULT FALSE);
"""

def connect():
    dsn = os.environ.get("DATABASE_URL", "").strip()
    if not dsn:
        raise RuntimeError("DATABASE_URL is missing. Copy backend/.env.example to backend/.env.")
    return psycopg.connect(dsn, row_factory=dict_row)

def init():
    with connect() as c:
        c.execute(SCHEMA)
