"""Findet und lädt Menü-PDFs von Betriebs-Webseiten – höflich und regelkonform.

Regeln:
  * robots.txt wird vor jedem Abruf geprüft (urllib.robotparser); verboten = überspringen.
  * Eigener, ehrlicher User-Agent mit Kontaktseite.
  * Max. 1 Anfrage pro Sekunde pro Domain, wenige Abrufe pro Tag (Menüs ändern sich wöchentlich).
  * Bedingte Requests (ETag / Last-Modified) + SHA-256, damit unveränderte PDFs nicht neu verarbeitet werden.
  * Nutzungsbedingungen der Seite respektieren; am besten Einverständnis des Betriebs (Opt-in) einholen.
"""
import hashlib
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

USER_AGENT = "LunchChBot/0.1 (+https://lunch.ch/bot)"   # Annahme: Info-Seite für Betreiber
KEYWORDS = ("mittag", "menu", "menü", "wochen", "lunch", "tages")
_last_hit: dict[str, float] = {}
_robots: dict[str, urllib.robotparser.RobotFileParser] = {}


def allowed(url: str) -> bool:
    host = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser(host + "/robots.txt")
        try:
            rp.read()
        except Exception:
            rp = None   # robots.txt nicht erreichbar → vorsichtig: nicht scrapen
        _robots[host] = rp
    rp = _robots[host]
    return bool(rp) and rp.can_fetch(USER_AGENT, url)


def polite_get(url: str, **kw) -> requests.Response | None:
    if not allowed(url):
        print(f"  robots.txt verbietet: {url}")
        return None
    host = urlparse(url).netloc
    wait = 1.0 - (time.time() - _last_hit.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    _last_hit[host] = time.time()
    headers = {"User-Agent": USER_AGENT, **kw.pop("headers", {})}
    return requests.get(url, headers=headers, timeout=20, **kw)


def find_menu_pdfs(page_url: str) -> list[str]:
    r = polite_get(page_url)
    if not r or r.status_code != 200:
        return []
    soup = BeautifulSoup(r.text, "html.parser")
    links = []
    for a in soup.find_all("a", href=True):
        href = urljoin(page_url, a["href"])
        label = (a.get_text(" ") + " " + href).lower()
        if href.lower().split("?")[0].endswith(".pdf") and any(k in label for k in KEYWORDS):
            links.append(href)
    return list(dict.fromkeys(links))


def download_pdf(url: str, cache_dir: Path, etag: str | None = None) -> tuple[Path | None, str | None, str | None]:
    """Gibt (Pfad, sha256, etag) zurück; Pfad=None wenn unverändert oder nicht erlaubt."""
    headers = {"If-None-Match": etag} if etag else {}
    r = polite_get(url, headers=headers)
    if not r or r.status_code == 304 or r.status_code != 200:
        return None, None, etag
    if not r.content.startswith(b"%PDF"):
        return None, None, None
    sha = hashlib.sha256(r.content).hexdigest()
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{sha[:16]}.pdf"
    path.write_bytes(r.content)
    return path, sha, r.headers.get("ETag")
