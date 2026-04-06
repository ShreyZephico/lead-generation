import csv
import json
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional

import requests


LISTING_URL = "https://www.reddit.com/r/forhire/new.json"
USER_ABOUT_URL = "https://www.reddit.com/user/{username}/about.json"
CSV_OUTPUT_FILE = r"C:\Users\shrey\Downloads\hacathon project\all_user_data_clean.csv"
JSON_OUTPUT_FILE = r"C:\Users\shrey\Downloads\hacathon project\all_user_data_raw.json"

PAGE_LIMIT = 2
PAGE_SIZE = 25
REQUEST_TIMEOUT = 30
REQUEST_DELAY_SECONDS = 3
MAX_RETRIES = 5

USER_AGENT = "windows:reddit-author-export:v1.0 (by /u/YOUR_REDDIT_USERNAME)"

CSV_COLUMNS = [
    "id",
    "username",
    "reddit_user_id",
    "created_utc",
    "total_karma",
    "comment_karma",
    "link_karma",
    "verified",
    "is_employee",
    "is_mod",
    "icon_img",
    "fetched_at",
]


def utc_from_epoch(epoch_value: Optional[float]) -> Optional[str]:
    if epoch_value is None:
        return None
    return datetime.fromtimestamp(epoch_value, tz=timezone.utc).isoformat()


def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        }
    )
    return session


def get_with_retry(
    session: requests.Session,
    url: str,
    params: Optional[Dict] = None,
) -> requests.Response:
    last_response: Optional[requests.Response] = None

    for attempt in range(MAX_RETRIES):
        response = session.get(url, params=params, timeout=REQUEST_TIMEOUT)
        last_response = response

        if response.status_code == 404:
            return response

        if response.status_code != 429:
            response.raise_for_status()
            return response

        retry_after = response.headers.get("Retry-After")
        if retry_after and retry_after.isdigit():
            wait_seconds = int(retry_after)
        else:
            wait_seconds = int(REQUEST_DELAY_SECONDS * (2 ** attempt))

        print(f"Rate limited on {url}. Waiting {wait_seconds} seconds...")
        time.sleep(wait_seconds)

    if last_response is None:
        raise requests.RequestException(f"No response received for {url}")

    last_response.raise_for_status()
    return last_response


def fetch_authors_from_listing(session: requests.Session) -> List[str]:
    authors = set()
    after: Optional[str] = None

    for page_no in range(1, PAGE_LIMIT + 1):
        params: Dict[str, object] = {"limit": PAGE_SIZE, "raw_json": 1}
        if after:
            params["after"] = after

        response = get_with_retry(session, LISTING_URL, params=params)
        payload = response.json()
        children = payload.get("data", {}).get("children", [])

        print(f"Listing page {page_no}: found {len(children)} posts")

        for child in children:
            post_data = child.get("data", {})
            username = post_data.get("author")
            if username and username not in {"[deleted]", "AutoModerator"}:
                authors.add(username)

        after = payload.get("data", {}).get("after")
        if not after:
            break

        time.sleep(REQUEST_DELAY_SECONDS)

    return sorted(authors)


def fetch_user_payload(session: requests.Session, username: str) -> Optional[Dict]:
    response = get_with_retry(
        session,
        USER_ABOUT_URL.format(username=username),
        params={"raw_json": 1},
    )

    if response.status_code == 404:
        return None

    payload = response.json()
    if not isinstance(payload, dict) or "data" not in payload:
        return None
    return payload


def build_clean_row(local_id: int, username: str, payload: Optional[Dict]) -> Dict:
    fetched_at = datetime.now(timezone.utc).isoformat()

    if not payload:
        return {
            "id": local_id,
            "username": username,
            "reddit_user_id": None,
            "created_utc": None,
            "total_karma": None,
            "comment_karma": None,
            "link_karma": None,
            "verified": None,
            "is_employee": None,
            "is_mod": None,
            "icon_img": None,
            "fetched_at": fetched_at,
        }

    data = payload.get("data", {})
    comment_karma = data.get("comment_karma") or 0
    link_karma = data.get("link_karma") or 0
    total_karma = data.get("total_karma")
    if total_karma is None:
        total_karma = comment_karma + link_karma

    return {
        "id": local_id,
        "username": data.get("name") or username,
        "reddit_user_id": data.get("id"),
        "created_utc": utc_from_epoch(data.get("created_utc")),
        "total_karma": total_karma,
        "comment_karma": comment_karma,
        "link_karma": link_karma,
        "verified": data.get("verified"),
        "is_employee": data.get("is_employee"),
        "is_mod": data.get("is_mod"),
        "icon_img": data.get("icon_img"),
        "fetched_at": fetched_at,
    }


def main() -> None:
    session = build_session()

    try:
        authors = fetch_authors_from_listing(session)
    except requests.HTTPError as exc:
        print(f"Listing HTTP error: {exc}")
        return
    except requests.RequestException as exc:
        print(f"Listing request failed: {exc}")
        return

    print(f"Found {len(authors)} unique authors")

    clean_rows: List[Dict] = []
    raw_rows: List[Dict] = []

    for index, username in enumerate(authors, start=1):
        try:
            payload = fetch_user_payload(session, username)
            clean_rows.append(build_clean_row(index, username, payload))
            raw_rows.append(
                {
                    "id": index,
                    "username": username,
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                    "raw_user": payload,
                }
            )
            print(f"Fetched user {index}/{len(authors)}: {username}")
            time.sleep(REQUEST_DELAY_SECONDS)
        except requests.HTTPError as exc:
            print(f"HTTP error for {username}: {exc}")
        except requests.RequestException as exc:
            print(f"Request failed for {username}: {exc}")

    with open(CSV_OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=CSV_COLUMNS,
            quoting=csv.QUOTE_ALL,
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(clean_rows)

    with open(JSON_OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(raw_rows, file, ensure_ascii=False, indent=2)

    print(f"Saved {len(clean_rows)} users to {CSV_OUTPUT_FILE}")
    print(f"Saved raw user data to {JSON_OUTPUT_FILE}")


if __name__ == "__main__":
    main()
