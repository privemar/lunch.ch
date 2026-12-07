"""Menüs, die ein Betrieb direkt als Text auf seiner Webseite zeigt (kein PDF).

Jeder Betrieb hat sein eigenes Layout, darum gibt es pro Betrieb eine kleine Auslese-Regel ("parser").
In sources.json: "menu_html": Adresse der Seite, "parser": Name der Regel unten.

Alle Regeln geben das gleiche zurück wie extract.parse_text: (menus, konfidenz)
  menus = [{"date": "2026-12-07", "items": [{"title", "description", "priceChf", "tags"}]}, ...]
"""
import datetime as dt
import re

from bs4 import BeautifulSoup

from extract import DAY_NAMES, clean_text, detect_tags, week_of

PRICE_IN_TEXT = re.compile(r"(?:CHF|Fr\.)\s*(\d{1,3})(?:[.,](\d{2}))?")
DATE_RE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")


def _item(title: str, description: str = "", price: float | None = None, tag_text: str | None = None) -> dict:
    """tag_text: woraus die Tags (vegi, Fleisch …) erkannt werden; ohne Angabe aus Titel + Beschreibung.
    So machen feste Zusätze wie «inkl. Menüsalat» nicht aus jedem Gericht einen Salat."""
    title = clean_text(title, 200)
    description = clean_text(description, 500)
    return {"title": title[:1].upper() + title[1:], "description": description, "priceChf": price,
            "tags": detect_tags(title + " " + (description if tag_text is None else tag_text))}


def _price(text: str) -> float | None:
    m = PRICE_IN_TEXT.search(text)
    if not m:
        return None
    p = float(f"{m.group(1)}.{m.group(2) or '00'}")
    return p if 0 < p < 1000 else None


def _monday(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


def _confidence(menus: list[dict], expected_days: int) -> float:
    if not menus:
        return 0.0
    n_items = sum(len(m["items"]) for m in menus)
    good = sum(1 for m in menus for i in m["items"] if len(i["title"]) > 3)
    return round(min(1.0, len(menus) / expected_days) * good / max(n_items, 1), 2)


def _text(el) -> str:
    return clean_text(el.get_text(" "), 500)


# --- Ziegler delikat essen, Oerlikon: «WOCHE 50 | 07. bis 12. Dezember 2026», Kästchen pro Tag -------------
def parse_ziegler(html: str, today: dt.date) -> tuple[list[dict], float]:
    soup = BeautifulSoup(html, "html.parser")
    week = None
    for el in soup.find_all(["p", "strong", "h1", "h2", "h3"]):
        t = el.get_text(" ")
        if "WOCHE" in t.upper():
            week = week_of(t)
            if week:
                break
    if not week:
        return [], 0.0   # ohne Datum lieber nichts zeigen als eine falsche Woche
    monday = _monday(week)
    menus = []
    for title_el in soup.select(".c-box__title"):
        day = DAY_NAMES.get(title_el.get_text(strip=True).lower())
        if day is None:
            continue
        box = title_el.find_parent(class_="c-box") or title_el.parent
        items = []
        for li in box.find_all("li"):
            t = _text(li)
            if not t:
                continue
            # «Kartoffelgratin | Butterreis» = Beilagen/Gemüse des Buffets
            items.append(_item(t.replace(" | ", ", "), "Mittagsbuffet zum Mitnehmen", tag_text=""))
        if items:
            menus.append({"date": (monday + dt.timedelta(days=day)).isoformat(), "items": items[:15]})
    return menus, _confidence(menus, 6)


# --- Panorama Brot: «Mittagsmenü vom 07.12 - 11.12», Zeilen mit Tag + Datum, Fleisch- und Vegi-Spalte ------
def parse_panorama(html: str, today: dt.date) -> tuple[list[dict], float]:
    soup = BeautifulSoup(html, "html.parser")
    root = soup.select_one(".wochenmenue") or soup
    menus = []
    for h3 in root.find_all("h3"):
        m = DATE_RE.fullmatch(h3.get_text(strip=True))
        if not m:
            continue
        try:
            date = dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            continue
        row = h3.find_parent(class_="row")
        if not row:
            continue
        items = []
        for col_i, col in enumerate(row.find_all("div", class_="col-md-5", recursive=False)):
            p = col.find("p")
            if not p:
                continue
            parts = [s.strip() for s in p.get_text("\n").split("\n") if s.strip() and s.strip() != "***"]
            if not parts:
                continue
            title, rest = parts[0], parts[1:]
            desc = ("mit " + ", ".join(rest)) if rest else ""
            items.append(_item(title, desc, _price(col.get_text(" "))))
        # Zwei Spalten «Fleisch-Menü» / «Vegetarisches-Menü». Nur wenn links wirklich Fleisch steht,
        # gilt rechts als Vegi (am Freitag gibt es z.B. in beiden Spalten Wähen).
        if len(items) == 2 and {"fleisch", "fisch"} & set(items[0]["tags"]):
            veg = items[1]
            veg["description"] = "Vegi-Menü · " + veg["description"] if veg["description"] else "Vegi-Menü"
            if "vegan" not in veg["tags"] and "vegetarisch" not in veg["tags"]:
                veg["tags"] = [t for t in veg["tags"] if t not in ("fleisch", "fisch")] + ["vegetarisch"]
        if items:
            menus.append({"date": date.isoformat(), "items": items})
    return menus, _confidence(menus, 5)


# --- Arnold's Bistro (Stadtmetzgerei Arnold), Glattbrugg: Überschriften MONTAG … FREITAG, ohne Datum ------
ARNOLD_EXTRA = {"wochenmenü": "Wochenmenü (jeden Tag)", "freitagsfisch": "Freitagsfisch"}


def parse_arnold(html: str, today: dt.date) -> tuple[list[dict], float]:
    """Die Seite nennt kein Datum. Sie wird übers Wochenende neu gemacht, darum: Mo–Fr = diese Woche,
    am Samstag/Sonntag wird nichts übernommen (die letzten Daten bleiben bis Montag stehen)."""
    if today.weekday() >= 5:
        return [], 0.0
    soup = BeautifulSoup(html, "html.parser")
    full = soup.get_text(" ")
    m = re.search(r"Alle Men[üu]s? kosten\s*CHF\s*(\d{1,3})[.,](\d{2})", full) or \
        re.search(r"Men[üu] und Wochenmen[üu]\s*CHF\s*(\d{1,3})[.,](\d{2})", full)
    price = float(f"{m.group(1)}.{m.group(2)}") if m else None
    monday = _monday(today)
    days: dict[int, list[dict]] = {}
    weekly = []
    for h3 in soup.find_all("h3"):
        head = h3.get_text(" ", strip=True).lower()
        if head == "preise":
            break
        day = DAY_NAMES.get(head)
        extra = ARNOLD_EXTRA.get(head)
        if day is None and not extra:
            continue
        dish = ""
        for sib in h3.find_all_next(["p", "h3"]):
            if sib.name == "h3":
                break
            t = _text(sib)
            if len(t) > 3:
                dish = t
                break
        if not dish:
            continue
        if day is not None:
            days.setdefault(day, []).append(_item(dish, "Menü inkl. Menüsalat", price, tag_text=""))
        elif extra == "Freitagsfisch":
            days.setdefault(4, []).append(_item(dish, "Freitagsfisch inkl. Menüsalat", price, tag_text="fisch"))
        else:
            weekly.append(_item(dish, "Wochenmenü inkl. Menüsalat", price, tag_text=""))
    if not days:
        return [], 0.0
    menus = []
    for d in range(5):
        items = days.get(d, []) + [w for w in weekly if all(w["title"] != i["title"] for i in days.get(d, []))]
        if items:
            menus.append({"date": (monday + dt.timedelta(days=d)).isoformat(), "items": items})
    return menus, _confidence(menus, 5)


PARSERS = {"ziegler": parse_ziegler, "panorama": parse_panorama, "arnold": parse_arnold}


def parse_html(parser: str, html: str | bytes, today: dt.date | None = None) -> tuple[list[dict], float]:
    return PARSERS[parser](html, today or dt.date.today())


def fetch_html(url: str) -> bytes | None:
    """Seite holen (robots.txt, Pausen und Grössengrenzen wie beim PDF-Abruf)."""
    from scrape import MAX_HTML_BYTES, _read_limited, polite_get
    r = polite_get(url)
    if not r or r.status_code != 200:
        return None
    body = _read_limited(r, MAX_HTML_BYTES)
    if body is None:
        return None
    return body   # BeautifulSoup erkennt die Zeichenkodierung selbst (meta charset)
