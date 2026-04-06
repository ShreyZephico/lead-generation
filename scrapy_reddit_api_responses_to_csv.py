import csv
import hashlib
import json
from datetime import datetime, timezone
from urllib.parse import urlencode

import scrapy
from scrapy.crawler import CrawlerProcess


LISTING_URL = "https://www.reddit.com/r/forhire/new.json"
CSV_OUTPUT_FILE = r"C:\Users\shrey\Downloads\hacathon project\reddit_api_responses_scrapy.csv"
JSON_OUTPUT_FILE = r"C:\Users\shrey\Downloads\hacathon project\reddit_api_responses_scrapy_raw.json"

PAGE_LIMIT = 2
PAGE_SIZE = 25
USER_AGENT = "windows:reddit-api-response-scrapy:v1.0 (by /u/YOUR_REDDIT_USERNAME)"

CSV_COLUMNS = [
    "id",
    "endpoint_family",
    "request_url",
    "http_status",
    "listing_after",
    "listing_before",
    "listing_dist",
    "response_sha256",
    "fetched_at",
]


class RedditApiResponsesSpider(scrapy.Spider):
    name = "reddit_api_responses"

    custom_settings = {
        "USER_AGENT": USER_AGENT,
        "ROBOTSTXT_OBEY": False,
        "DOWNLOAD_DELAY": 3,
        "AUTOTHROTTLE_ENABLED": True,
        "AUTOTHROTTLE_START_DELAY": 3,
        "AUTOTHROTTLE_MAX_DELAY": 30,
        "RETRY_TIMES": 5,
        "LOG_LEVEL": "ERROR",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.clean_rows = []
        self.raw_rows = []
        self.row_id = 1

    def start_requests(self):
        params = {"limit": PAGE_SIZE}
        url = f"{LISTING_URL}?{urlencode(params)}"
        yield scrapy.Request(
            url=url,
            callback=self.parse_listing,
            meta={"params": params, "page_no": 1},
        )

    def parse_listing(self, response):
        payload = json.loads(response.text)
        listing_data = payload.get("data", {})

        self.clean_rows.append(
            {
                "id": self.row_id,
                "endpoint_family": "subreddit_new",
                "request_url": response.url,
                "http_status": response.status,
                "listing_after": listing_data.get("after"),
                "listing_before": listing_data.get("before"),
                "listing_dist": listing_data.get("dist"),
                "response_sha256": hashlib.sha256(response.text.encode("utf-8")).hexdigest(),
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            }
        )

        self.raw_rows.append(
            {
                "id": self.row_id,
                "endpoint_family": "subreddit_new",
                "request_url": response.url,
                "request_params": response.meta.get("params", {}),
                "http_status": response.status,
                "listing_after": listing_data.get("after"),
                "listing_before": listing_data.get("before"),
                "listing_dist": listing_data.get("dist"),
                "response_sha256": hashlib.sha256(response.text.encode("utf-8")).hexdigest(),
                "raw_payload": payload,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            }
        )

        self.row_id += 1

        page_no = response.meta.get("page_no", 1)
        after = listing_data.get("after")
        if after and page_no < PAGE_LIMIT:
            params = {"limit": PAGE_SIZE, "after": after}
            next_url = f"{LISTING_URL}?{urlencode(params)}"
            yield scrapy.Request(
                url=next_url,
                callback=self.parse_listing,
                meta={"params": params, "page_no": page_no + 1},
            )

    def closed(self, reason):
        with open(CSV_OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=CSV_COLUMNS,
                quoting=csv.QUOTE_ALL,
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(self.clean_rows)

        with open(JSON_OUTPUT_FILE, "w", encoding="utf-8") as file:
            json.dump(self.raw_rows, file, ensure_ascii=False, indent=2)

        print(f"Saved {len(self.clean_rows)} rows to {CSV_OUTPUT_FILE}")
        print(f"Saved raw responses to {JSON_OUTPUT_FILE}")


if __name__ == "__main__":
    process = CrawlerProcess()
    process.crawl(RedditApiResponsesSpider)
    process.start()
