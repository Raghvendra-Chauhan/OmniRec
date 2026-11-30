"""
Download locally cached thumbnails for OmniRec.
Run from the project root:
    python scripts/fetch_posters.py

Uses Wikipedia's free REST summary endpoint (no API key). Some Wikimedia image
hosts may deny automated requests; those titles are skipped and the app uses
its built-in designed fallback covers.
"""
import csv
import re
import time
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import requests

ROOT = Path(__file__).resolve().parents[1]
CSV_FILE = ROOT / "data" / "processed" / "omnirec_multiuser_recommendations.csv"
OUT_DIR = ROOT / "assets" / "posters"
OUT_DIR.mkdir(parents=True, exist_ok=True)

DEMO_TITLES = [
    "The Conjuring", "Stree", "Bhool Bhulaiyaa", "A Quiet Place", "Get Out",
    "Wednesday", "Train to Busan", "The Haunting of Hill House",
    "Demon Slayer", "Coraline", "The Silent Patient", "Stranger Things",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
})

def filename(title):
    return re.sub(r"[^a-z0-9]+", "_", title.casefold()).strip("_") + ".jpg"

def clean_image_url(url):
    parts = urlsplit(url)
    # Wikimedia tracking query parameters are unnecessary and can trigger denials.
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))

def fetch_thumbnail(title):
    api_url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + quote(title.replace(" ", "_"))
    response = SESSION.get(api_url, timeout=15)
    if response.status_code != 200:
        return None
    data = response.json()
    image_url = data.get("thumbnail", {}).get("source")
    if not image_url:
        return None

    image_url = clean_image_url(image_url)
    headers = {
        "Referer": "https://en.wikipedia.org/",
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
    }
    image_response = SESSION.get(image_url, headers=headers, timeout=20)
    image_response.raise_for_status()
    if not image_response.headers.get("Content-Type", "").startswith("image/"):
        return None
    return image_response.content

titles = list(DEMO_TITLES)
if CSV_FILE.exists():
    with CSV_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            title = (row.get("title") or "").strip()
            if title and title not in titles:
                titles.append(title)

saved = 0
failed = []
for index, title in enumerate(titles, start=1):
    destination = OUT_DIR / filename(title)
    if destination.exists() and destination.stat().st_size > 0:
        saved += 1
        print(f"[{index}/{len(titles)}] Already cached: {title}")
        continue
    try:
        image_bytes = fetch_thumbnail(title)
        if image_bytes:
            destination.write_bytes(image_bytes)
            saved += 1
            print(f"[{index}/{len(titles)}] Saved: {title}")
        else:
            failed.append(title)
            print(f"[{index}/{len(titles)}] No thumbnail: {title}")
    except requests.RequestException as exc:
        failed.append(title)
        print(f"[{index}/{len(titles)}] Download blocked/failed: {title} ({exc})")
    except Exception as exc:
        failed.append(title)
        print(f"[{index}/{len(titles)}] Failed: {title} ({exc})")
    time.sleep(0.2)

print(f"\nFinished. Cached {saved}/{len(titles)} images in {OUT_DIR}")
if failed:
    print(f"{len(failed)} titles will use OmniRec fallback covers.")
