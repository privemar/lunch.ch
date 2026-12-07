"""PDF → einheitliches Menü-Format (siehe ../schema/menu.schema.json).

Stufe 1 (hier umgesetzt): regelbasierte Extraktion mit pdfplumber.
  Erkennt Wochentage/Daten, Preise (CHF / Fr. / 14.50 / 14.-) und Ernährungs-Tags.
Stufe 2 (Skizze): Wenn die Konfidenz tief ist (z.B. eingescannte PDFs, freie Layouts),
  OCR (z.B. Tesseract) und/oder ein LLM nutzen, das direkt JSON im Schema liefert.
  Danach: Menü kommt in eine Prüf-Warteschlange statt direkt online.
"""
import datetime as dt
import os
import re
import unicodedata
import pdfplumber

# Sicherheitsgrenzen gegen präparierte oder riesige PDFs
MAX_FILE_BYTES = 15 * 1024 * 1024
MAX_PAGES = 10
MAX_TEXT_CHARS = 200_000

DAY_NAMES = {"montag": 0, "dienstag": 1, "mittwoch": 2, "donnerstag": 3, "freitag": 4, "samstag": 5, "sonntag": 6,
             "mo": 0, "di": 1, "mi": 2, "do": 3, "fr": 4, "sa": 5, "so": 6}
DAY_RE = re.compile(r"^(Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag|Mo|Di|Mi|Do|Fr|Sa|So)\b[,.:]?\s*"
                    r"(?:(\d{1,2})\.(\d{1,2})\.(\d{2,4})?)?\s*(.*)$", re.I)
PRICE_RE = re.compile(r"(?:CHF|SFr\.?|Fr\.)?\s*(\d{1,3})(?:[.,](\d{2})|\.–|\.-)\s*$")
FILLER_RE = re.compile(r"[\s.·…_]{3,}$")
SKIP_RE = re.compile(r"preise|mwst|inkl\.|änderungen vorbehalten|guten appetit", re.I)

TAG_KEYWORDS = {
    "vegan": ["vegan"],
    "vegetarisch": ["vegetarisch", "vegi", "veggie"],
    "glutenfrei": ["glutenfrei"],
    "laktosefrei": ["laktosefrei"],
    "fisch": ["fisch", "lachs", "egli", "thon", "forelle", "crevetten"],
    "fleisch": ["fleisch", "schinken", "poulet", "rind", "schwein", "kalb", "bratwurst", "geschnetzeltes",
                "hack", "cordon bleu", "brät", "speck", "hamburger"],
    "suppe": ["suppe"],
    "salat": ["salat", "salad"],
    "dessert": ["dessert", "kuchen", "torte", "apfelwähe"],
}


def clean_text(s: str, max_len: int) -> str:
    """Steuerzeichen und unsichtbare Zeichen entfernen, Leerraum vereinheitlichen, Länge begrenzen."""
    s = "".join(ch for ch in s if unicodedata.category(ch)[0] != "C" or ch in "\n\t")
    return re.sub(r"\s+", " ", s).strip()[:max_len]


def detect_tags(text: str) -> list[str]:
    t = text.lower()
    tags = [tag for tag, words in TAG_KEYWORDS.items() if any(w in t for w in words)]
    if "vegan" in tags or "vegetarisch" in tags:
        tags = [x for x in tags if x not in ("fleisch", "fisch")] if "fleisch" not in t and "fisch" not in t else tags
    return tags


def _date_for(weekday: int | None, day: str | None, month: str | None, year: str | None, ref: dt.date) -> dt.date:
    if day and month:
        y = int(year) if year else ref.year
        if y < 100:
            y += 2000
        d = dt.date(y, int(month), int(day))
        if not year and (d - ref).days > 180:   # Jahreswechsel (Menü vom Dezember im Januar gelesen)
            d = d.replace(year=y - 1)
        return d
    monday = ref - dt.timedelta(days=ref.weekday())
    return monday + dt.timedelta(days=weekday or 0)


def _split_title(text: str) -> tuple[str, str]:
    m = re.match(r"^(.*?)\s*\((.+)\)\s*$", text)
    if m:
        return m.group(1), m.group(2)
    if " – " in text:
        a, b = text.split(" – ", 1)
        return a, b
    return text, ""


def parse_text(text: str, ref: dt.date | None = None) -> tuple[list[dict], float]:
    ref = ref or dt.date.today()
    menus: dict[str, list[dict]] = {}
    current_date = None
    last_item = None
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    candidate_lines = 0
    for line in lines:
        rest = line
        m = DAY_RE.match(line)
        if m:
            current_date = _date_for(DAY_NAMES[m.group(1).lower()], m.group(2), m.group(3), m.group(4), ref)
            rest = m.group(5).strip()
            last_item = None
            if not rest:
                continue
        pm = PRICE_RE.search(rest)
        if pm and current_date:
            candidate_lines += 1
            price = float(f"{pm.group(1)}.{pm.group(2) or '00'}")
            body = FILLER_RE.sub("", rest[:pm.start()]).strip(" .-–")
            title, desc = _split_title(body)
            if not 0 < price < 1000:
                continue   # unplausibler Preis
            item = {"title": clean_text(title, 200), "description": clean_text(desc, 500), "priceChf": price, "tags": []}
            menus.setdefault(current_date.isoformat(), []).append(item)
            last_item = item
        elif last_item and not SKIP_RE.search(rest) and len(rest) < 80:
            # Folgezeile = Beschreibung / Hinweis zum letzten Gericht
            last_item["description"] = clean_text(last_item["description"] + " " + rest, 500)
        elif SKIP_RE.search(rest):
            last_item = None
    for items in menus.values():
        for it in items:
            it["tags"] = detect_tags(it["title"] + " " + it["description"])
            if it["description"].lower() in {"vegan", "vegetarisch", "fisch", "fleisch", "dessert",
                                             "glutenfrei", "vegetarisch glutenfrei", "vegan glutenfrei"}:
                it["description"] = ""   # reiner Tag, keine echte Beschreibung
    result = [{"date": d, "items": its} for d, its in sorted(menus.items())]
    n_items = sum(len(m["items"]) for m in result)
    # einfache Konfidenz: gibt es Tage + Preise, und wie viele Gerichte haben einen Titel?
    confidence = 0.0 if n_items == 0 else round(min(1.0, 0.5 + 0.1 * len(result)) *
                                                sum(1 for m in result for i in m["items"] if len(i["title"]) > 3) / n_items, 2)
    return result, confidence


def extract_pdf(path: str, ref: dt.date | None = None) -> tuple[list[dict], float, str]:
    if os.path.getsize(path) > MAX_FILE_BYTES:
        return [], 0.0, ""
    try:
        with pdfplumber.open(path) as pdf:
            if len(pdf.pages) > MAX_PAGES:
                return [], 0.0, ""   # Menükarten haben wenige Seiten; alles darüber → manuell prüfen
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)[:MAX_TEXT_CHARS]
    except Exception as e:   # defekte/präparierte PDFs dürfen die Pipeline nicht stoppen
        print(f"  PDF nicht lesbar: {type(e).__name__}")
        return [], 0.0, ""
    if len(text.strip()) < 30:
        # Vermutlich ein Scan → Stufe 2 (OCR / LLM) nötig
        return [], 0.0, text
    menus, conf = parse_text(text, ref)
    return menus, conf, text


def extract_with_llm(pdf_text_or_images, schema: dict):  # pragma: no cover - Skizze
    """Stufe 2 (nicht aktiv): PDF-Text oder Seitenbilder an ein LLM geben mit der Anweisung
    'Gib die Mittagsmenüs als JSON gemäss diesem Schema zurück', Ergebnis gegen das Schema validieren
    und mit confidence < 1 in die manuelle Prüfung legen."""
    raise NotImplementedError


if __name__ == "__main__":
    import json, sys
    menus, conf, _ = extract_pdf(sys.argv[1])
    print(json.dumps({"confidence": conf, "menus": menus}, ensure_ascii=False, indent=2))
