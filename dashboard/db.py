"""Cached, read-only PostgreSQL access for local and hosted dashboards."""
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]


class DatabaseUnavailable(Exception):
    pass


@st.cache_resource
def engine():
    local_env = ROOT / ".env"
    load_dotenv(local_env)
    try:
        secret_url = st.secrets.get("DASHBOARD_DATABASE_URL") or st.secrets.get("DATABASE_URL")
    except FileNotFoundError:
        secret_url = None
    url = secret_url or os.getenv("DASHBOARD_DATABASE_URL") or os.getenv("DATABASE_URL", "")
    if not url.startswith("postgresql+psycopg://"):
        raise DatabaseUnavailable()
    db = create_engine(url, hide_parameters=True, pool_pre_ping=True,
                       pool_size=2, max_overflow=2, connect_args={"connect_timeout": 8})
    if secret_url or not local_env.is_file():
        with db.connect() as conn:
            if conn.exec_driver_sql("SELECT current_user").scalar_one() != "industrialflow_reader":
                raise DatabaseUnavailable()
    return db


@st.cache_data(ttl=120, max_entries=128, show_spinner=False)
def read(sql, params=None):
    try:
        with engine().begin() as conn:
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            conn.exec_driver_sql("SET LOCAL statement_timeout = '20s'")
            return pd.read_sql_query(text(sql), conn, params=params or {})
    except Exception:
        raise DatabaseUnavailable("Dashboard data is unavailable.") from None
