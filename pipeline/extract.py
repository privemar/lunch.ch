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
PRICE_RE = re.compile(r"(?:CHF|SFr\.?|Fr\.)?\s*(\d{1,3})(?:[.,](\d{2})|\.\s?[–—-]+)\s*$")
FILLER_RE = re.compile(r"[\s.·…_]{3,}$")
SKIP_RE = re.compile(r"preise|mwst|inkl\.|änderungen vorbehalten|guten appetit|wir verwenden|deklaration|"
                     r"ausnahmen sind|herkunft", re.I)
# "Täglich erhältlich:" – Gerichte, die jeden Tag der Woche gelten (bis zur ersten Tages-Überschrift)
DAILY_RE = re.compile(r"^(täglich|jeden tag|die ganze woche|ganze woche)\b", re.I)
# "Vom 7. bis 11. Dezember 2026" / "7.12.–11.12.2026" → Woche, für die das Menü gilt
MONTHS = {"januar": 1, "februar": 2, "märz": 3, "maerz": 3, "april": 4, "mai": 5, "juni": 6, "juli": 7,
          "august": 8, "september": 9, "oktober": 10, "november": 11, "dezember": 12}
WEEK_RE = re.compile(r"(?:vom\s+)?(\d{1,2})\.\s*(?:(\d{1,2})\.|([a-zäöü]+))?\s*(?:bis|[–—-])\s*(\d{1,2})\.\s*"
                     r"(?:(\d{1,2})\.|([a-zäöü]+))\s*(\d{4})", re.I)
# "Tageshit: Warmer Bauernschüblig …" → Bezeichnung wird zur Beschreibung
LABEL_RE = re.compile(r"^([A-ZÄÖÜ][\wäöüÄÖÜ ]{2,20}):\s+(.+)$")

TAG_KEYWORDS = {
    "vegan": ["vegan"],
    "vegetarisch": ["vegetarisch", "vegi", "veggie"],
    "glutenfrei": ["glutenfrei"],
    "laktosefrei": ["laktosefrei"],
    "fisch": ["fisch", "lachs", "salmone", "egli", "thon", "forelle", "crevetten"],
    "fleisch": ["fleisch", "schinken", "poulet", "rind", "schwein", "kalb", "bratwurst", "geschnetzeltes",
                "hack", "cordon bleu", "cordon-bleu", "brät", "speck", "hamburger", "wurst", "schüblig",
                "tatar", "bolognese", "roastbeef", "entrecôte", "involtini", "bäckchen", "salami",
                "kutteln", "lamm", "truten", "gulasch", "voressen"],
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


def week_of(text: str) -> dt.date | None:
    """Sucht im Kopf des PDFs die Woche ("Vom 7. bis 11. Dezember 2026") und gibt das Startdatum zurück."""
    for line in text.splitlines()[:15]:
        m = WEEK_RE.search(line)
        if not m:
            continue
        d1, m1num, m1name, _d2, m2num, m2name, year = m.groups()
        month2 = int(m2num) if m2num else MONTHS.get((m2name or "").lower())
        month1 = int(m1num) if m1num else MONTHS.get((m1name or "").lower(), month2)
        if not month1 or not month2:
            continue
        y1 = int(year) - (1 if month1 > month2 else 0)   # z.B. "29. Dezember bis 2. Januar 2027"
        try:
            return dt.date(y1, month1, int(d1))
        except ValueError:
            continue
    return None


def parse_text(text: str, ref: dt.date | None = None) -> tuple[list[dict], float]:
    ref = ref or dt.date.today()
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    week = week_of(text)
    if week:
        ref = week   # Menü gilt für die im PDF genannte Woche, nicht für die aktuelle
    menus: dict[str, list[dict]] = {}
    daily: list[dict] = []
    in_daily = False
    current_date = None
    last_item = None
    candidate_lines = 0
    for line in lines:
        rest = line
        if DAILY_RE.match(line) and not current_date:
            in_daily = True
            last_item = None
            continue
        m = DAY_RE.match(line)
        if m:
            in_daily = False
            current_date = _date_for(DAY_NAMES[m.group(1).lower()], m.group(2), m.group(3), m.group(4), ref)
            rest = m.group(5).strip()
            last_item = None
            if not rest:
                continue
        pm = PRICE_RE.search(rest)
        if pm and (current_date or in_daily):
            candidate_lines += 1
            price = float(f"{pm.group(1)}.{pm.group(2) or '00'}")
            body = FILLER_RE.sub("", rest[:pm.start()]).strip(" .-–—")
            label = ""
            lm = LABEL_RE.match(body)
            if lm:
                label, body = lm.group(1).strip(), lm.group(2).strip()
            title, desc = _split_title(body)
            if label:
                desc = f"{label} · {desc}" if desc else label
            title = title[:1].upper() + title[1:]
            if not 0 < price < 1000:
                continue   # unplausibler Preis
            item = {"title": clean_text(title, 200), "description": clean_text(desc, 500), "priceChf": price, "tags": []}
            if in_daily:
                daily.append(item)
            else:
                menus.setdefault(current_date.isoformat(), []).append(item)
            last_item = item
        elif last_item and not SKIP_RE.search(rest) and len(rest) < 80:
            # Folgezeile = Beschreibung / Hinweis zum letzten Gericht
            last_item["description"] = clean_text(last_item["description"] + " " + rest, 500)
        elif SKIP_RE.search(rest):
            last_item = None
    if daily:
        days = menus.keys() or [(ref - dt.timedelta(days=ref.weekday()) + dt.timedelta(days=i)).isoformat()
                                for i in range(5)]
        for d in list(days):
            menus.setdefault(d, []).extend({**it, "description": it["description"] or "Täglich erhältlich"}
                                           for it in daily)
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


def extract_pdf(path: str, ref: dt.date | None = None, layout: str | None = None) -> tuple[list[dict], float, str]:
    if os.path.getsize(path) > MAX_FILE_BYTES:
        return [], 0.0, ""
    try:
        with pdfplumber.open(path) as pdf:
            if len(pdf.pages) > MAX_PAGES:
                return [], 0.0, ""   # Menükarten haben wenige Seiten; alles darüber → manuell prüfen
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)[:MAX_TEXT_CHARS]
            words = [w for page in pdf.pages for w in page.extract_words(keep_blank_chars=False)][:20_000] \
                if layout in LAYOUTS else []
    except Exception as e:   # defekte/präparierte PDFs dürfen die Pipeline nicht stoppen
        print(f"  PDF nicht lesbar: {type(e).__name__}")
        return [], 0.0, ""
    if len(text.strip()) < 30:
        # Vermutlich ein Scan → Stufe 2 (OCR / LLM) nötig
        return [], 0.0, text
    if layout in LAYOUTS:
        menus, conf = LAYOUTS[layout](words, text, ref)
    else:
        menus, conf = parse_text(text, ref)
    return menus, conf, text


# --- Besondere PDF-Layouts einzelner Betriebe ------------------------------------------------------------

FLEISCHLI_HEADS = ("FLEISCH-MENÜ", "VEGETARISCHES", "SUPPE")
FLEISCHLI_KIND = ("Fleisch-Menü", "Vegi-Menü", "Suppe")


def parse_fleischli(words: list[dict], text: str, ref: dt.date | None = None) -> tuple[list[dict], float]:
    """Bäckerei Fleischli: drei Spalten (Fleisch-Menü | Vegetarisches Menü | Suppe), Preise im Kopf,
    darunter pro Wochentag eine Zeile: erste Zeile je Spalte = Gericht, weitere Zeilen = Beilagen.
    Die Spalten werden über die x-Position der Wörter getrennt (der reine Text vermischt sie)."""
    week = week_of(text)
    if not week:
        return [], 0.0
    monday = week - dt.timedelta(days=week.weekday())
    # Spaltengrenzen aus den Überschriften
    heads = [next((w for w in words if w["text"].upper().startswith(h)), None) for h in FLEISCHLI_HEADS]
    if not all(heads):
        return [], 0.0
    starts = [w["x0"] for w in heads]
    if not starts[0] < starts[1] < starts[2]:
        return [], 0.0
    head_bottom = max(w["bottom"] for w in heads)
    # Preise: erste Zeile mit «Fr.» unter den Überschriften, nach Spalte
    prices: list[float | None] = [None, None, None]
    for w in words:
        if w["top"] > head_bottom and w["top"] < head_bottom + 40:
            m = re.fullmatch(r"(\d{1,3})[.,](\d{2})", w["text"])
            if m:
                col = 2 if w["x0"] >= starts[2] - 5 else 1 if w["x0"] >= starts[1] - 5 else 0
                prices[col] = prices[col] or float(f"{m.group(1)}.{m.group(2)}")
    # Wörter zu Zeilen pro Spalte zusammensetzen (gleiche Höhe ±3 pt)
    rows: list[tuple[float, int, list[str]]] = []   # (top, spalte, wörter)
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if w["top"] <= head_bottom:
            continue
        col = 2 if w["x0"] >= starts[2] - 5 else 1 if w["x0"] >= starts[1] - 5 else 0
        for r in rows:
            if abs(r[0] - w["top"]) <= 3 and r[1] == col:
                r[2].append(w["text"])
                break
        else:
            rows.append((w["top"], col, [w["text"]]))
    rows.sort(key=lambda r: (r[0], r[1]))
    menus = []
    day = None
    cols: list[list[str]] = [[], [], []]

    def flush():
        if day is None:
            return
        items = []
        for c in range(3):
            lines = cols[c]
            if not lines:
                continue
            title = lines[0]
            desc = ""
            for l in lines[1:]:   # «Gemüse-» + «Symphonie» → «Gemüse-Symphonie»
                desc = desc + l if desc.endswith("-") else (desc + " " + l if desc else l)
            desc = re.sub(r"\s*,\s*$", "", desc)
            title = clean_text(title, 200)
            it = {"title": title, "description": clean_text(f"{FLEISCHLI_KIND[c]} · {desc}" if desc else FLEISCHLI_KIND[c], 500),
                  "priceChf": prices[c], "tags": detect_tags(title + " " + desc + (" suppe" if c == 2 else ""))}
            if c == 1 and "vegan" not in it["tags"] and "vegetarisch" not in it["tags"]:
                it["tags"] = [t for t in it["tags"] if t not in ("fleisch", "fisch")] + ["vegetarisch"]
            items.append(it)
        if items:
            menus.append({"date": (monday + dt.timedelta(days=day)).isoformat(), "items": items})

    for top, col, ws in rows:
        line = " ".join(ws).strip()
        if SKIP_RE.search(line) or line.lower().startswith(("wir verwenden", "auf anfrage", "oder nach hause")):
            if col == 0:
                break
            continue
        d = DAY_NAMES.get(line.lower().strip(":"))
        if d is not None and line.isupper():
            flush()
            day, cols = d, [[], [], []]
            continue
        if day is not None:
            cols[col].append(line)
    flush()
    n = sum(len(m["items"]) for m in menus)
    conf = 0.0 if not n else round(min(1.0, len(menus) / 5) * min(1.0, n / (len(menus) * 3)), 2)
    return menus, conf


LAYOUTS = {"fleischli": parse_fleischli}   # {"name": funktion(wörter, text, ref) -> (menus, konfidenz)}


def extract_with_llm(pdf_text_or_images, schema: dict):  # pragma: no cover - Skizze
    """Stufe 2 (nicht aktiv): PDF-Text oder Seitenbilder an ein LLM geben mit der Anweisung
    'Gib die Mittagsmenüs als JSON gemäss diesem Schema zurück', Ergebnis gegen das Schema validieren
    und mit confidence < 1 in die manuelle Prüfung legen."""
    raise NotImplementedError


if __name__ == "__main__":
    import json, sys
    menus, conf, _ = extract_pdf(sys.argv[1])
    print(json.dumps({"confidence": conf, "menus": menus}, ensure_ascii=False, indent=2))
