"""Download the full ClinicalTrials.gov registry as one CSV file.

Uses the official ClinicalTrials.gov API v2 (https://clinicaltrials.gov/data-api/api)
with format=csv, which returns the same columns as the website's CSV download,
so build_clinical_trials_landscape.py can read it unchanged.

Run:  python fetch_ctgov.py --output raw/ctg-studies.csv
Also writes output/data_snapshot.json with the registry's data timestamp.
"""

from __future__ import annotations

import argparse
import gzip
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://clinicaltrials.gov/api/v2"
PAGE_SIZE = 1000  # the API maximum
PAUSE_SECONDS = 1.0  # stay well under the API's rate limit
USER_AGENT = "clinical-trials-landscape-dashboard (github.com/gunjanohri)"


def get(url: str, retries: int = 6) -> tuple[str, dict[str, str]]:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip", "User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=180) as resp:
                body = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return body.decode("utf-8"), {k.lower(): v for k, v in resp.headers.items()}
        except Exception as exc:  # network hiccups and 429/5xx responses
            wait = 5 * 2 ** attempt
            print(f"  request failed ({exc}); retrying in {wait}s")
            time.sleep(wait)
    raise RuntimeError(f"Giving up after {retries} attempts: {url}")


def download(output: Path) -> int:
    output.parent.mkdir(parents=True, exist_ok=True)
    params = {"format": "csv", "pageSize": PAGE_SIZE, "countTotal": "true"}
    header: str | None = None
    pages = 0
    total = None
    token = None
    with output.open("w", encoding="utf-8", newline="") as fh:
        while True:
            query = dict(params, **({"pageToken": token} if token else {}))
            text, headers = get(f"{API}/studies?{urllib.parse.urlencode(query)}")
            total = total or headers.get("x-total-count")
            lines = text.split("\n", 1)
            if header is None:
                header = lines[0].rstrip("\r")
                fh.write(text)
            elif lines[0].rstrip("\r") == header:
                fh.write(lines[1] if len(lines) > 1 else "")  # drop a repeated header row
            else:
                fh.write(text)
            if not text.endswith("\n"):
                fh.write("\n")
            pages += 1
            if pages % 50 == 0:
                print(f"  {pages} pages downloaded (about {pages * PAGE_SIZE:,} of {total} studies)")
            token = headers.get("x-next-page-token")
            if not token:
                break
            time.sleep(PAUSE_SECONDS)
    print(f"Downloaded {pages} pages; registry reports {total} studies.")
    return int(total) if total else 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", default="raw/ctg-studies.csv")
    parser.add_argument("--snapshot", default="output/data_snapshot.json")
    args = parser.parse_args()

    version, _ = get(f"{API}/version")
    data_timestamp = json.loads(version).get("dataTimestamp")
    print(f"ClinicalTrials.gov data timestamp: {data_timestamp}")

    total = download(Path(args.output))

    snapshot = Path(args.snapshot)
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    snapshot.write_text(json.dumps({"data_timestamp": data_timestamp, "registry_total": total}, indent=2) + "\n")


if __name__ == "__main__":
    main()
