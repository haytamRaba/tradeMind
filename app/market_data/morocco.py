"""Read public Moroccan market tables and news listings."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from html.parser import HTMLParser
import re
from threading import Lock
from time import monotonic
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

INDICES_URL = "https://tradingeconomics.com/morocco/stock-market"
BOARD_URL = "https://www.yuna.ma/bourse/en-direct"
NEWS_URLS = {
    "overview": "https://aujourdhui.ma/",
    "economics": "https://aujourdhui.ma/category/economie",
}


class ListingParser(HTMLParser):
    """Collect table rows and linked headings from a public listing."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self.headings: list[tuple[str, str]] = []
        self.table = None
        self.row = None
        self.cell = None
        self.heading = None
        self.href = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table" and self.table is None:
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
        elif tag in ("h2", "h3", "h4"):
            self.heading = []
            self.href = None
        elif tag == "a" and self.heading is not None:
            self.href = attrs.get("href")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        if self.heading is not None:
            self.heading.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None
        elif tag in ("h2", "h3", "h4") and self.heading is not None:
            if self.href:
                self.headings.append((" ".join("".join(self.heading).split()), self.href))
            self.heading = None
            self.href = None


def read_listing(url: str) -> ListingParser:
    request = Request(url, headers={"User-Agent": "TradeMind/1.0"})
    with urlopen(request, timeout=12) as response:
        content = response.read(5_000_000)
    parser = ListingParser()
    parser.feed(content.decode("utf-8", errors="replace"))
    return parser


def table_with_columns(listing: ListingParser, required: tuple[str, ...]) -> list[list[str]]:
    for table in listing.tables:
        for i, row in enumerate(table):
            header = " ".join(row).casefold()
            if all(column in header for column in required):
                return [item for item in table[i + 1:] if len(item) >= 3]
    return []


def news_items(listing: ListingParser, base: str) -> list[dict]:
    result = []
    seen = set()
    for title, href in listing.headings:
        url = urljoin(base, href)
        parsed = urlparse(url)
        if parsed.hostname != "aujourdhui.ma" or parsed.scheme != "https":
            continue
        if not title or url in seen or parsed.path.rstrip("/") in ("", "/category/economie"):
            continue
        if not re.search(
            r"maroc|casablanca|rabat|tanger|marrakech|agadir|khouribga|"
            r"\b(ocp|oncf|bam|ammc|inwi|dirhams?|mmdh|dh)\b",
            title + " " + parsed.path,
            re.IGNORECASE,
        ):
            continue
        seen.add(url)
        result.append({"title": title, "url": url, "source": "Aujourd’hui le Maroc"})
        if len(result) == 12:
            break
    return result


_cache: dict[str, tuple[float, dict]] = {}
_lock = Lock()
_observations: dict[str, deque] = {}


def market_number(value: str) -> float | None:
    cleaned = re.sub(r"[^0-9,.-]", "", value.replace("−", "-"))
    if not cleaned:
        return None
    if "," in cleaned and "." in cleaned and cleaned.rfind(".") > cleaned.rfind(","):
        cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def cached_listing(key: str, ttl: int, load) -> dict:
    with _lock:
        entry = _cache.get(key)
    if entry and monotonic() - entry[0] < ttl:
        return entry[1]
    try:
        data = load()
        data["fetched_at"] = datetime.now(timezone.utc).isoformat()
        data["stale"] = False
    except (OSError, ValueError):
        fallback = {**entry[1], "stale": True} if entry else {
            "fetched_at": None, "stale": True, "unavailable": True
        }
        with _lock:
            _cache[key] = (monotonic(), fallback)
        return fallback
    with _lock:
        _cache[key] = (monotonic(), data)
    return data


def market_data() -> dict:
    def load_indices():
        index_rows = table_with_columns(read_listing(INDICES_URL), ("indexes", "price", "day"))
        indices = [[row[0], row[1], row[4], row[6]] for row in index_rows if len(row) >= 7]
        if not indices:
            raise ValueError("Published market tables were unavailable")
        now = datetime.now(timezone.utc).isoformat()
        with _lock:
            for row in indices:
                value = market_number(row[1])
                if value is not None:
                    history = _observations.setdefault(row[0], deque(maxlen=500))
                    history.append({"time": now, "value": value})
            observations = {name: list(points) for name, points in _observations.items()}
        return {
            "indices": indices,
            "observations": observations,
            "source_date": index_rows[0][7] if len(index_rows[0]) > 7 else None,
        }

    def load_board():
        rows = table_with_columns(read_listing(BOARD_URL), ("valeur", "isin", "cours"))
        board = [[row[1], row[3], row[4], row[5]] for row in rows if len(row) >= 6]
        if not board:
            raise ValueError("Published quote board was unavailable")
        return {"board": board}

    indices = cached_listing("indices", 120, load_indices)
    board = cached_listing("board", 120, load_board)
    return {
        **indices,
        "board": board.get("board", []),
        "indices_url": INDICES_URL,
        "board_url": BOARD_URL,
        "stale": indices["stale"] or board["stale"],
        "unavailable": bool(indices.get("unavailable") and board.get("unavailable")),
        "board_unavailable": bool(board.get("unavailable")),
        "indices_unavailable": bool(indices.get("unavailable")),
    }


def news_data(category: str) -> dict:
    url = NEWS_URLS[category]
    return cached_listing(
        "news:" + category,
        900,
        lambda: {"items": news_items(read_listing(url), url), "source_url": url},
    )
