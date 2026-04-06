import csv
import os
from getpass import getpass
from pathlib import Path
from typing import Optional

import psycopg


BASE_DIR = Path(__file__).resolve().parent
CSV_FILE = BASE_DIR / "reddit_api_responses_scrapy.csv"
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


def parse_int(value: Optional[str]) -> Optional[int]:
    if value is None or value == "":
        return None
    return int(value)


def ensure_table(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS reddit_api_responses (
                id BIGINT PRIMARY KEY,
                endpoint_family VARCHAR(100),
                request_url TEXT,
                http_status INT,
                listing_after VARCHAR(50),
                listing_before VARCHAR(50),
                listing_dist INT,
                response_sha256 VARCHAR(100),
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
                    "endpoint_family": row.get("endpoint_family") or None,
                    "request_url": row.get("request_url") or None,
                    "http_status": parse_int(row.get("http_status")),
                    "listing_after": row.get("listing_after") or None,
                    "listing_before": row.get("listing_before") or None,
                    "listing_dist": parse_int(row.get("listing_dist")),
                    "response_sha256": row.get("response_sha256") or None,
                    "fetched_at": row.get("fetched_at") or None,
                }

                cur.execute(
                    """
                    INSERT INTO reddit_api_responses (
                        id,
                        endpoint_family,
                        request_url,
                        http_status,
                        listing_after,
                        listing_before,
                        listing_dist,
                        response_sha256,
                        fetched_at
                    )
                    VALUES (
                        %(id)s,
                        %(endpoint_family)s,
                        %(request_url)s,
                        %(http_status)s,
                        %(listing_after)s,
                        %(listing_before)s,
                        %(listing_dist)s,
                        %(response_sha256)s,
                        %(fetched_at)s
                    )
                    ON CONFLICT (id) DO UPDATE
                    SET
                        endpoint_family = EXCLUDED.endpoint_family,
                        request_url = EXCLUDED.request_url,
                        http_status = EXCLUDED.http_status,
                        listing_after = EXCLUDED.listing_after,
                        listing_before = EXCLUDED.listing_before,
                        listing_dist = EXCLUDED.listing_dist,
                        response_sha256 = EXCLUDED.response_sha256,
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
        print(f"Loaded {count} rows from {CSV_FILE} into table reddit_api_responses")


if __name__ == "__main__":
    main()
