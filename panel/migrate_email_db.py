import json
import os
import sqlite3
from pathlib import Path

import pymysql

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CONFIG_PATH = DATA_DIR / "config.json"
EMAIL_DB_PATH = DATA_DIR / "email.db"


def _load_config():
    if not CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _mysql_config():
    config = _load_config()
    email_db = config.get("email_db", {}).get("mysql", {})
    return {
        "host": os.getenv("EMAIL_DB_HOST", email_db.get("host", "")),
        "port": int(os.getenv("EMAIL_DB_PORT", email_db.get("port", 3306) or 3306)),
        "user": os.getenv("EMAIL_DB_USER", email_db.get("user", "")),
        "password": os.getenv("EMAIL_DB_PASSWORD", email_db.get("password", "")),
        "database": os.getenv("EMAIL_DB_NAME", email_db.get("database", "")),
        "charset": os.getenv("EMAIL_DB_CHARSET", email_db.get("charset", "utf8mb4") or "utf8mb4"),
    }


def _ensure_mysql_table(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS email_accounts (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                email VARCHAR(255) NOT NULL,
                provider VARCHAR(64) NOT NULL,
                provider_id VARCHAR(128),
                provider_data LONGTEXT,
                status VARCHAR(32),
                activation_link TEXT,
                created_at BIGINT,
                updated_at BIGINT,
                last_error TEXT,
                UNIQUE KEY idx_email_accounts_email (email)
            ) CHARACTER SET utf8mb4
            """
        )


def _load_sqlite_rows():
    if not EMAIL_DB_PATH.exists():
        return []
    conn = sqlite3.connect(EMAIL_DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.execute("SELECT * FROM email_accounts ORDER BY id ASC")
        rows = [dict(row) for row in cursor.fetchall()]
        return rows
    finally:
        conn.close()


def main():
    mysql_cfg = _mysql_config()
    missing = [key for key in ("host", "user", "database") if not mysql_cfg.get(key)]
    if missing:
        raise SystemExit(f"Missing MySQL config: {', '.join(missing)}")

    rows = _load_sqlite_rows()
    print(f"SQLite rows: {len(rows)}")

    conn = pymysql.connect(
        host=mysql_cfg["host"],
        user=mysql_cfg["user"],
        password=mysql_cfg["password"],
        database=mysql_cfg["database"],
        port=mysql_cfg["port"],
        charset=mysql_cfg["charset"],
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        connect_timeout=10,
    )
    try:
        _ensure_mysql_table(conn)
        with conn.cursor() as cursor:
            for row in rows:
                cursor.execute(
                    """
                    INSERT INTO email_accounts
                    (id, email, provider, provider_id, provider_data, status, activation_link, created_at, updated_at, last_error)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        email = VALUES(email),
                        provider = VALUES(provider),
                        provider_id = VALUES(provider_id),
                        provider_data = VALUES(provider_data),
                        status = VALUES(status),
                        activation_link = VALUES(activation_link),
                        created_at = VALUES(created_at),
                        updated_at = VALUES(updated_at),
                        last_error = VALUES(last_error)
                    """,
                    (
                        row.get("id"),
                        row.get("email"),
                        row.get("provider"),
                        row.get("provider_id"),
                        row.get("provider_data"),
                        row.get("status"),
                        row.get("activation_link"),
                        row.get("created_at"),
                        row.get("updated_at"),
                        row.get("last_error"),
                    ),
                )
        print("MySQL migration complete.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
