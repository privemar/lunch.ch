"""Findet und lädt Menü-PDFs von Betriebs-Webseiten – höflich und regelkonform.

Regeln:
  * robots.txt wird vor jedem Abruf geprüft (urllib.robotparser); verboten = überspringen.
  * Eigener, ehrlicher User-Agent mit Kontaktseite.
  * Max. 1 Anfrage pro Sekunde pro Domain, wenige Abrufe pro Tag (Menüs ändern sich wöchentlich).
  * Bedingte Requests (ETag / Last-Modified) + SHA-256, damit unveränderte PDFs nicht neu verarbeitet werden.
  * Nutzungsbedingungen der Seite respektieren; am besten Einverständnis des Betriebs (Opt-in) einholen.
"""
import hashlib
import re
import ipaddress
import socket
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

USER_AGENT = "LunchChBot/0.1 (+https://lunch.ch/bot)"   # Annahme: Info-Seite für Betreiber
KEYWORDS = ("mittag", "menu", "menü", "wochen", "lunch", "tages")

# --- Sicherheitsgrenzen ---
TIMEOUT = (5, 20)                 # (Verbindungsaufbau, Lesen) in Sekunden
MAX_HTML_BYTES = 2 * 1024 * 1024  # Webseiten grösser als 2 MB werden nicht gelesen
MAX_PDF_BYTES = 15 * 1024 * 1024  # PDFs grösser als 15 MB werden nicht geladen
MAX_REDIRECTS = 5
MAX_PDF_LINKS = 10

_last_hit: dict[str, float] = {}
_robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT
_session.trust_env = False        # keine Proxy-/netrc-Zugangsdaten aus der Umgebung mitsenden


def safe_url(url: str) -> bool:
    """Nur http(s) zu öffentlichen Adressen. Verhindert, dass ein präparierter Link den Scraper
    auf interne Dienste (localhost, Router, Cloud-Metadaten 169.254.169.254 …) lenkt (SSRF)."""
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
        return False
    try:
        infos = socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80))
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global or ip.is_multicast:
            return False
    return True


def _read_limited(r: requests.Response, limit: int) -> bytes | None:
    if int(r.headers.get("Content-Length") or 0) > limit:
        return None
    buf = bytearray()
    for chunk in r.iter_content(64 * 1024):
        buf += chunk
        if len(buf) > limit:
            return None
    return bytes(buf)


def allowed(url: str) -> bool:
    """robots.txt nach RFC 9309: 404 = alles erlaubt, 401/403/5xx/Fehler = nichts scrapen."""
    u = urlparse(url)
    host = f"{u.scheme}://{u.netloc}"
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser(host + "/robots.txt")
        try:
            if not safe_url(host + "/robots.txt"):
                raise ValueError("unsichere Adresse")
            r = _session.get(host + "/robots.txt", timeout=TIMEOUT, stream=True, allow_redirects=True)
            if 400 <= r.status_code < 500 and r.status_code not in (401, 403):
                rp.allow_all = True
            elif r.status_code == 200:
                body = _read_limited(r, 512 * 1024) or b""
                rp.parse(body.decode("utf-8", "replace").splitlines())
            else:
                rp = None
        except Exception:
            rp = None   # robots.txt nicht erreichbar → vorsichtig: nicht scrapen
        _robots[host] = rp
    rp = _robots[host]
    return bool(rp) and rp.can_fetch(USER_AGENT, url)


def polite_get(url: str, headers: dict | None = None) -> requests.Response | None:
    """GET mit robots.txt, Pause pro Domain, Timeout und geprüften Weiterleitungen (jede Station wird
    erneut auf robots.txt und sichere Adresse geprüft). Antwort wird gestreamt (Grösse prüft der Aufrufer)."""
    for _ in range(MAX_REDIRECTS + 1):
        if not safe_url(url):
            print(f"  unsichere oder ungültige Adresse übersprungen: {url}")
            return None
        if not allowed(url):
            print(f"  robots.txt verbietet: {url}")
            return None
        host = urlparse(url).netloc
        wait = 1.0 - (time.time() - _last_hit.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last_hit[host] = time.time()
        r = _session.get(url, headers=headers or {}, timeout=TIMEOUT, stream=True, allow_redirects=False)
        if r.is_redirect and r.headers.get("Location"):
            url = urljoin(url, r.headers["Location"])
            r.close()
            continue
        return r
    print(f"  zu viele Weiterleitungen: {url}")
    return None


def find_menu_pdfs(page_url: str) -> list[str]:
    r = polite_get(page_url)
    if not r or r.status_code != 200:
        return []
    body = _read_limited(r, MAX_HTML_BYTES)
    if body is None:
        print(f"  Seite zu gross, übersprungen: {page_url}")
        return []
    soup = BeautifulSoup(body, "html.parser")
    links = []
    for a in soup.find_all("a", href=True):
        href = urljoin(page_url, a["href"])
        label = (a.get_text(" ") + " " + href).lower()
        if urlparse(href).scheme not in ("http", "https"):
            continue
        if href.lower().split("?")[0].endswith(".pdf") and any(k in label for k in KEYWORDS):
            links.append(href)
    links = list(dict.fromkeys(links))
    # Stehen mehrere Wochen-PDFs auf der Seite (z.B. «Menuekarte_KW5026…» und ein altes «…KW3426…»),
    # kommt das neuste zuerst. Ohne Kalenderwoche im Namen bleibt die Reihenfolge der Seite.
    def kw(href: str) -> tuple[int, int]:
        m = re.search(r"KW[_-]?(\d{2})[_-]?(\d{2})(?!\d)", href, re.I)
        return (int(m.group(2)), int(m.group(1))) if m else (0, 0)
    links.sort(key=kw, reverse=True)
    return links[:MAX_PDF_LINKS]


def download_pdf(url: str, cache_dir: Path, etag: str | None = None) -> tuple[Path | None, str | None, str | None]:
    """Gibt (Pfad, sha256, etag) zurück; Pfad=None wenn unverändert oder nicht erlaubt."""
    headers = {"If-None-Match": etag} if etag else {}
    r = polite_get(url, headers=headers)
    if not r or r.status_code == 304 or r.status_code != 200:
        return None, None, etag
    content = _read_limited(r, MAX_PDF_BYTES)
    if content is None:
        print(f"  PDF zu gross (> {MAX_PDF_BYTES // 1024 // 1024} MB), übersprungen: {url}")
        return None, None, None
    if not content.startswith(b"%PDF"):
        return None, None, None
    sha = hashlib.sha256(content).hexdigest()
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{sha[:16]}.pdf"   # Dateiname aus Prüfsumme, nie aus der URL
    path.write_bytes(content)
    return path, sha, r.headers.get("ETag")


MAX_IMG_BYTES = 2 * 1024 * 1024
IMG_TYPES = {b"\x89PNG\r\n\x1a\n": "png", b"\xff\xd8\xff": "jpg", b"RIFF": "webp"}


def download_logo(url: str, dest_dir: Path, name: str) -> Path | None:
    """Lädt ein Logo (PNG/JPEG/WebP, max. 2 MB) mit denselben Regeln wie die PDFs.
    Der Dateiname kommt aus der Betriebs-ID, nie aus der URL; der Typ wird am Inhalt erkannt."""
    r = polite_get(url)
    if not r or r.status_code != 200:
        host = urlparse(url).scheme + "://" + urlparse(url).netloc
        why = "robots.txt verbietet oder nicht lesbar" if host in _robots and not allowed(url) else \
              f"HTTP {r.status_code}" if r else "nicht erreichbar"
        print(f"  Logo nicht geladen ({why}): {url}")
        return None
    content = _read_limited(r, MAX_IMG_BYTES)
    if not content:
        print(f"  Logo zu gross oder leer: {url}")
        return None
    ext = next((e for magic, e in IMG_TYPES.items() if content.startswith(magic)), None)
    if ext == "webp" and content[8:12] != b"WEBP":
        ext = None
    if not ext:
        print(f"  Logo ist kein PNG/JPEG/WebP, übersprungen: {url}")
        return None
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = dest_dir / f"{name}.{ext}"
    path.write_bytes(content)
    return path
