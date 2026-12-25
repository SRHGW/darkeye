import os
import re
import time
from datetime import datetime, timezone, timedelta
from urllib.parse import urljoin, urlparse, urldefrag

import requests
import libsql
from bs4 import BeautifulSoup


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

SOURCE_URL = "https://tor.taxi/"
SOURCE_NAME = "tor.taxi"

TOR_PROXY = "socks5h://127.0.0.1:9050"

MAX_RUNTIME = int(os.getenv("DARKEYE_MAX_MINUTES", "340")) * 60
MAX_DEPTH = 2
MAX_PAGE_SIZE = 1_000_000
REQUEST_TIMEOUT = 30
REQUEST_DELAY = 2

# Alternate between new URLs and scheduled revisits.
PREFER_REVISIT = True

ONION_PATTERN = re.compile(
    r"^[a-z2-7]{56}\.onion$",
    re.IGNORECASE
)

ALLOWED_CATEGORIES = {
    "official": [
        "official", "tor project", "documentation"
    ],
    "news": [
        "news", "journal", "media", "press"
    ],
    "search": [
        "search engine", "search engines"
    ],
    "privacy": [
        "privacy", "security", "encryption"
    ]
}

EXCLUDED_TERMS = [
    "links you should avoid",
    "drug marketplace",
    "weapons marketplace",
    "stolen credit cards",
    "stolen accounts",
    "ransomware for sale",
    "malware for sale"
]


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

def connect_database():
    return libsql.connect(
        database=os.environ["DARKEYE_TURSO_DATABASE_URL"],
        auth_token=os.environ["DARKEYE_TURSO_AUTH_TOKEN"]
    )


def create_tables(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL UNIQUE,
            onion_host TEXT NOT NULL,
            source TEXT,
            category TEXT,
            title TEXT,
            description TEXT,
            body_text TEXT,
            status TEXT NOT NULL,
            http_status INTEGER,
            response_time_ms INTEGER,
            first_seen_at TEXT NOT NULL,
            last_checked_at TEXT NOT NULL,
            next_check_at TEXT
        )
    """)

    # Migrate databases created before scheduled revisits existed.
    columns = db.execute("PRAGMA table_info(pages)").fetchall()
    column_names = {column[1] for column in columns}

    if "next_check_at" not in column_names:
        db.execute("ALTER TABLE pages ADD COLUMN next_check_at TEXT")

    # Existing indexed pages become eligible for their first revisit.
    db.execute("""
        UPDATE pages
        SET next_check_at = last_checked_at
        WHERE next_check_at IS NULL
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS crawl_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            depth INTEGER NOT NULL DEFAULT 0,
            discovered_from TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            attempts INTEGER NOT NULL DEFAULT 0,
            next_attempt_at TEXT,
            first_seen_at TEXT NOT NULL
        )
    """)

    db.commit()


# --------------------------------------------------
# URL VALIDATION
# --------------------------------------------------

def valid_onion_url(url):
    try:
        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https"):
            return False

        if not parsed.hostname:
            return False

        if not ONION_PATTERN.fullmatch(parsed.hostname):
            return False

        if parsed.username or parsed.password:
            return False

        return True

    except Exception:
        return False


def normalize_url(url):
    url = urldefrag(url)[0].strip()

    if not valid_onion_url(url):
        return None

    return url


# --------------------------------------------------
# TOR CONNECTION
# --------------------------------------------------

def tor_session():
    session = requests.Session()

    session.proxies = {
        "http": TOR_PROXY,
        "https": TOR_PROXY
    }

    session.headers.update({
        "User-Agent": "DarkEye-Indexer/1.0"
    })

    return session


# --------------------------------------------------
# SOURCE COLLECTION
# --------------------------------------------------

def detect_category(text):
    text = text.lower()

    if any(term in text for term in EXCLUDED_TERMS):
        return None

    for category, keywords in ALLOWED_CATEGORIES.items():
        if any(keyword in text for keyword in keywords):
            return category

    return None


def collect_tor_taxi():
    print("[DarkEye] Collecting Tor Taxi addresses...")

    response = requests.get(
        SOURCE_URL,
        timeout=REQUEST_TIMEOUT,
        headers={"User-Agent": "DarkEye-Indexer/1.0"}
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    addresses = {}

    for link in soup.find_all("a", href=True):
        href = link["href"]

        headings = link.find_all_previous(
            ["h1", "h2", "h3", "h4"],
            limit=1
        )

        heading = (
            headings[0].get_text(" ", strip=True)
            if headings else ""
        )

        parent_text = (
            link.parent.get_text(" ", strip=True)
            if link.parent else ""
        )

        context = (
            heading + " " +
            link.get_text(" ", strip=True) + " " +
            parent_text
        )

        category = detect_category(context)

        if not category:
            continue

        matches = re.findall(
            r"[a-z2-7]{56}\.onion",
            href,
            re.IGNORECASE
        )

        for address in matches:
            url = "http://" + address.lower()
            addresses[url] = category

    print(
        f"[DarkEye] {len(addresses)} addresses discovered."
    )

    return addresses


# --------------------------------------------------
# QUEUE MANAGEMENT
# --------------------------------------------------

def add_to_queue(db, url, category, depth=0, source=None):
    url = normalize_url(url)

    if not url:
        return

    now = datetime.now(timezone.utc).isoformat()

    db.execute("""
        INSERT OR IGNORE INTO crawl_queue (
            url,
            category,
            depth,
            discovered_from,
            status,
            attempts,
            first_seen_at
        )
        VALUES (?, ?, ?, ?, 'pending', 0, ?)
    """, (url, category, depth, source, now))


def get_next_page(db):
    global PREFER_REVISIT

    now = datetime.now(timezone.utc).isoformat()

    queued = db.execute("""
        SELECT id, url, category, depth, attempts
        FROM crawl_queue
        WHERE status IN ('pending', 'retry')
          AND attempts < 5
          AND (
              next_attempt_at IS NULL
              OR datetime(next_attempt_at) <= datetime(?)
          )
        ORDER BY id ASC
        LIMIT 1
    """, (now,)).fetchone()

    revisit = db.execute("""
        SELECT id, url, category
        FROM pages
        WHERE status IN ('active', 'unavailable', 'redirect')
          AND next_check_at IS NOT NULL
          AND datetime(next_check_at) <= datetime(?)
        ORDER BY datetime(next_check_at) ASC
        LIMIT 1
    """, (now,)).fetchone()

    if queued and revisit:
        if PREFER_REVISIT:
            PREFER_REVISIT = False
            return (revisit[0], revisit[1], revisit[2], 0, 0, True)

        PREFER_REVISIT = True
        return (*queued, False)

    if revisit:
        return (revisit[0], revisit[1], revisit[2], 0, 0, True)

    if queued:
        return (*queued, False)

    return None


# --------------------------------------------------
# PAGE EXTRACTION
# --------------------------------------------------

def extract_page(html):
    soup = BeautifulSoup(html, "html.parser")

    title = (
        soup.title.get_text(" ", strip=True)
        if soup.title else ""
    )

    description = ""

    meta = soup.find(
        "meta",
        attrs={"name": re.compile("description", re.I)}
    )

    if meta:
        description = meta.get("content", "")

    for element in soup([
        "script", "style", "noscript",
        "iframe", "svg", "form"
    ]):
        element.decompose()

    body = soup.body or soup

    text = body.get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text)

    return (
        title[:500],
        description[:2000],
        text[:100000],
        soup
    )


def content_is_excluded(title, description, body):
    content = (
        title + " " + description + " " + body[:15000]
    ).lower()

    return any(
        term in content
        for term in EXCLUDED_TERMS
    )


# --------------------------------------------------
# PAGE VISIT THROUGH TOR
# --------------------------------------------------

def visit_page(session, url):
    start = time.monotonic()

    try:
        response = session.get(
            url,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
            stream=True
        )

        status_code = response.status_code

        if status_code in (301, 302, 303, 307, 308):
            location = response.headers.get("Location", "")
            redirected = normalize_url(urljoin(url, location))
            response.close()

            # Only follow redirects on the same onion host.
            if (
                redirected
                and urlparse(redirected).hostname
                == urlparse(url).hostname
            ):
                return {
                    "status": "redirect",
                    "redirect": redirected,
                    "http_status": status_code
                }

            return {
                "status": "excluded",
                "http_status": status_code
            }

        if status_code != 200:
            response.close()

            return {
                "status": "unavailable",
                "http_status": status_code
            }

        content_type = response.headers.get(
            "Content-Type", ""
        ).lower()

        if (
            "text/html" not in content_type
            and "application/xhtml+xml" not in content_type
        ):
            response.close()

            return {
                "status": "excluded",
                "http_status": status_code
            }

        chunks = []
        total_size = 0

        for chunk in response.iter_content(16384):
            total_size += len(chunk)

            if total_size > MAX_PAGE_SIZE:
                response.close()

                return {
                    "status": "too_large",
                    "http_status": status_code
                }

            chunks.append(chunk)

        encoding = response.encoding or "utf-8"
        response.close()

        html = b"".join(chunks).decode(
            encoding,
            errors="replace"
        )

        title, description, body, soup = extract_page(html)

        elapsed = int(
            (time.monotonic() - start) * 1000
        )

        if content_is_excluded(title, description, body):
            return {
                "status": "excluded",
                "http_status": status_code
            }

        links = []
        current_host = urlparse(url).hostname

        for anchor in soup.find_all("a", href=True):
            target = normalize_url(
                urljoin(url, anchor["href"])
            )

            if (
                target
                and urlparse(target).hostname == current_host
            ):
                links.append(target)

        return {
            "status": "active",
            "http_status": status_code,
            "elapsed": elapsed,
            "title": title,
            "description": description,
            "body": body,
            "links": list(set(links))
        }

    except requests.RequestException as error:
        print(f"[DarkEye] Connection error: {error}")

        return {
            "status": "unavailable"
        }


# --------------------------------------------------
# SAVE RESULTS
# --------------------------------------------------

def save_page(db, url, category, result, source, is_revisit=False):
    now = datetime.now(timezone.utc)
    host = urlparse(url).hostname

    if result["status"] == "active":
        next_check = now + timedelta(days=3)
    elif is_revisit:
        next_check = now + timedelta(days=1)
    else:
        next_check = None

    next_check_at = (
        next_check.isoformat()
        if next_check else None
    )

    db.execute("""
        INSERT INTO pages (
            url, onion_host, source, category,
            title, description, body_text,
            status, http_status, response_time_ms,
            first_seen_at, last_checked_at, next_check_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        ON CONFLICT(url) DO UPDATE SET
            category = excluded.category,
            title = CASE
                WHEN excluded.status = 'unavailable'
                THEN pages.title
                ELSE excluded.title
            END,
            description = CASE
                WHEN excluded.status = 'unavailable'
                THEN pages.description
                ELSE excluded.description
            END,
            body_text = CASE
                WHEN excluded.status = 'unavailable'
                THEN pages.body_text
                ELSE excluded.body_text
            END,
            status = excluded.status,
            http_status = excluded.http_status,
            response_time_ms = excluded.response_time_ms,
            last_checked_at = excluded.last_checked_at,
            next_check_at = excluded.next_check_at
    """, (
        url,
        host,
        source,
        category,
        result.get("title", ""),
        result.get("description", ""),
        result.get("body", ""),
        result["status"],
        result.get("http_status"),
        result.get("elapsed"),
        now.isoformat(),
        now.isoformat(),
        next_check_at
    ))


def update_queue(db, page_id, status, attempts):
    if status == "unavailable" and attempts < 4:
        db.execute("""
            UPDATE crawl_queue
            SET status = 'retry',
                attempts = ?,
                next_attempt_at = datetime('now', '+1 day')
            WHERE id = ?
        """, (attempts + 1, page_id))

    else:
        final_status = (
            "done"
            if status in (
                "active", "excluded", "too_large", "redirect"
            )
            else "failed"
        )

        db.execute("""
            UPDATE crawl_queue
            SET status = ?,
                attempts = ?,
                next_attempt_at = NULL
            WHERE id = ?
        """, (final_status, attempts + 1, page_id))

    db.commit()


# --------------------------------------------------
# MAIN CRAWL
# --------------------------------------------------

def main():
    start = time.monotonic()

    db = connect_database()
    create_tables(db)

    # Discover new addresses
    try:
        seeds = collect_tor_taxi()

        for url, category in seeds.items():
            add_to_queue(
                db,
                url,
                category,
                depth=0,
                source=SOURCE_NAME
            )

        db.commit()

    except Exception as error:
        print(f"[DarkEye] Source error: {error}")

    session = tor_session()

    try:
        while time.monotonic() - start < MAX_RUNTIME:
            item = get_next_page(db)

            if not item:
                print("[DarkEye] Queue empty.")
                break

            page_id, url, category, depth, attempts, is_revisit = item

            print(
                f"[DarkEye] Revisiting {url}"
                if is_revisit
                else f"[DarkEye] Visiting {url}"
            )

            result = visit_page(session, url)
            status = result["status"]

            if status == "redirect":
                if is_revisit:
                    save_page(
                        db, url, category, result,
                        SOURCE_NAME, is_revisit=True
                    )

                add_to_queue(
                    db,
                    result["redirect"],
                    category,
                    depth,
                    url
                )

            elif status == "active":
                save_page(
                    db,
                    url,
                    category,
                    result,
                    SOURCE_NAME,
                    is_revisit=is_revisit
                )

                if depth < MAX_DEPTH:
                    for link in result["links"]:
                        add_to_queue(
                            db,
                            link,
                            category,
                            depth + 1,
                            url
                        )

                print(
                    f"[DarkEye] Indexed: {result['title']}"
                )

            elif status in (
                "unavailable", "excluded", "too_large"
            ):
                save_page(
                    db,
                    url,
                    category,
                    result,
                    SOURCE_NAME,
                    is_revisit=is_revisit
                )

            if not is_revisit:
                update_queue(
                    db,
                    page_id,
                    status,
                    attempts
                )

            time.sleep(REQUEST_DELAY)

    finally:
        session.close()
        db.close()

    print("[DarkEye] Daily crawl finished.")


if __name__ == "__main__":
    main()