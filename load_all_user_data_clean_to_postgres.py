import csv
import os
from getpass import getpass
from pathlib import Path
from typing import Optional

import psycopg


BASE_DIR = Path(__file__).resolve().parent
CSV_FILE = BASE_DIR / "all_user_data_clean.csv"
ENV_FILE = BASE_DIR / ".env"


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


load_env_file(ENV_FILE)

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "reddit_db")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD")


def dsn() -> str:
    db_password = DB_PASSWORD or getpass("Enter PostgreSQL password for user 'postgres': ")
    return (
        f"host={DB_HOST} port={DB_PORT} dbname={DB_NAME} "
        f"user={DB_USER} password={db_password}"
    )


def parse_bool(value: Optional[str]) -> Optional[bool]:
    if value is None or value == "":
        return None
    return value.strip().lower() == "true"


def parse_int(value: Optional[str]) -> Optional[int]:
    if value is None or value == "":
        return None
    return int(value)


def ensure_table(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS auther (
                id BIGINT PRIMARY KEY,
                username VARCHAR(100),
                reddit_user_id VARCHAR(30) UNIQUE,
                created_utc TIMESTAMPTZ,
                total_karma BIGINT,
                comment_karma BIGINT,
                link_karma BIGINT,
                verified BOOLEAN,
                is_employee BOOLEAN,
                is_mod BOOLEAN,
                icon_img TEXT,
                fetched_at TIMESTAMPTZ
            );
            """
        )
    conn.commit()


def load_csv_rows(conn: psycopg.Connection) -> int:
    inserted = 0

    with open(CSV_FILE, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        with conn.cursor() as cur:
            for row in reader:
                record = {
                    "id": parse_int(row.get("id")),
                    "username": row.get("username") or None,
                    "reddit_user_id": row.get("reddit_user_id") or None,
                    "created_utc": row.get("created_utc") or None,
                    "total_karma": parse_int(row.get("total_karma")),
                    "comment_karma": parse_int(row.get("comment_karma")),
                    "link_karma": parse_int(row.get("link_karma")),
                    "verified": parse_bool(row.get("verified")),
                    "is_employee": parse_bool(row.get("is_employee")),
                    "is_mod": parse_bool(row.get("is_mod")),
                    "icon_img": row.get("icon_img") or None,
                    "fetched_at": row.get("fetched_at") or None,
                }

                cur.execute(
                    """
                    INSERT INTO auther (
                        id,
                        username,
                        reddit_user_id,
                        created_utc,
                        total_karma,
                        comment_karma,
                        link_karma,
                        verified,
                        is_employee,
                        is_mod,
                        icon_img,
                        fetched_at
                    )
                    VALUES (
                        %(id)s,
                        %(username)s,
                        %(reddit_user_id)s,
                        %(created_utc)s,
                        %(total_karma)s,
                        %(comment_karma)s,
                        %(link_karma)s,
                        %(verified)s,
                        %(is_employee)s,
                        %(is_mod)s,
                        %(icon_img)s,
                        %(fetched_at)s
                    )
                    ON CONFLICT (reddit_user_id) DO UPDATE
                    SET
                        id = EXCLUDED.id,
                        username = EXCLUDED.username,
                        created_utc = EXCLUDED.created_utc,
                        total_karma = EXCLUDED.total_karma,
                        comment_karma = EXCLUDED.comment_karma,
                        link_karma = EXCLUDED.link_karma,
                        verified = EXCLUDED.verified,
                        is_employee = EXCLUDED.is_employee,
                        is_mod = EXCLUDED.is_mod,
                        icon_img = EXCLUDED.icon_img,
                        fetched_at = EXCLUDED.fetched_at;
                    """,
                    record,
                )
                inserted += 1

    conn.commit()
    return inserted


def main() -> None:
    with psycopg.connect(dsn()) as conn:
        ensure_table(conn)
        count = load_csv_rows(conn)
        print(f"Loaded {count} rows from {CSV_FILE} into table auther")


if __name__ == "__main__":
    main()
