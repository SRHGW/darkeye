import os
import re
from datetime import datetime, timezone

import requests
import libsql
from bs4 import BeautifulSoup

SOURCE_URL = "https://tor.taxi/"
SOURCE_NAME = "tor.taxi"

ONION_PATTERN = re.compile(
    r"[a-z2-7]{56}\.onion",
    re.IGNORECASE
)

# Catégories que DarkEye accepte d'indexer
CATEGORY_KEYWORDS = {
    "official": [
        "official", "tor project", "documentation"
    ],
    "news": [
        "news", "journal", "media", "press"
    ],
    "search": [
        "search engine", "search engines",
        "search", "directory"
    ],
    "privacy": [
        "privacy", "security", "encryption"
    ]
}

EXCLUDED_KEYWORDS = [
    "market", "marketplace", "drug",
    "weapon", "fraud", "scam",
    "links you should avoid"
]


def detect_category(context):
    text = context.lower()

    if any(word in text for word in EXCLUDED_KEYWORDS):
        return None

    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(word in text for word in keywords):
            return category

    return None


def collect_addresses():
    print("[DarkEye] Fetching Tor Taxi...")

    response = requests.get(
        SOURCE_URL,
        timeout=30,
        headers={
            "User-Agent": "DarkEye-Indexer/1.0"
        }
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    addresses = {}
    current_heading = ""

    for element in soup.find_all(
        ["h1", "h2", "h3", "h4", "a"]
    ):
        if element.name in ["h1", "h2", "h3", "h4"]:
            current_heading = element.get_text(
                " ", strip=True
            )
            continue

        href = element.get("href", "")
        anchor_text = element.get_text(" ", strip=True)

        context = (
            current_heading + " " +
            anchor_text + " " +
            element.parent.get_text(" ", strip=True)
        )

        category = detect_category(context)

        if not category:
            continue

        matches = ONION_PATTERN.findall(
            href + " " + anchor_text
        )

        for address in matches:
            url = "http://" + address.lower()
            addresses[url] = category

    print(
        f"[DarkEye] {len(addresses)} addresses collected."
    )

    return addresses


def save_to_turso(addresses):
    db = libsql.connect(
        database=os.environ["DARKEYE_TURSO_DATABASE_URL"],
        auth_token=os.environ["DARKEYE_TURSO_AUTH_TOKEN"]
    )

    db.execute("""
        CREATE TABLE IF NOT EXISTS onion_addresses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL UNIQUE,
            source TEXT NOT NULL,
            category TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            first_seen_at TEXT NOT NULL,
            last_seen_at TEXT NOT NULL
        )
    """)

    now = datetime.now(timezone.utc).isoformat()

    for url, category in addresses.items():
        db.execute("""
            INSERT INTO onion_addresses (
                url,
                source,
                category,
                status,
                first_seen_at,
                last_seen_at
            )
            VALUES (?, ?, ?, 'pending', ?, ?)

            ON CONFLICT(url) DO UPDATE SET
                category = excluded.category,
                last_seen_at = excluded.last_seen_at
        """, (
            url,
            SOURCE_NAME,
            category,
            now,
            now
        ))

    db.commit()
    db.close()

    print("[DarkEye] Turso database updated.")


def main():
    addresses = collect_addresses()

    if not addresses:
        print("[DarkEye] No eligible addresses found.")
        return

    save_to_turso(addresses)

    print("[DarkEye] Collection completed.")


if __name__ == "__main__":
    main()
