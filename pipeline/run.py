"""Pipeline: Quellen lesen → PDF holen (Webseite oder lokal) → extrahieren → Daten für die Web-App schreiben.

  python3 run.py            # nur lokale Beispiel-PDFs (offline); echte Betriebe behalten ihre letzten Daten
  python3 run.py --online   # echte Betriebe frisch von ihrer Webseite holen (robots.txt wird geprüft)
  python3 run.py --online --ohne-beispiele   # nur echte Betriebe veröffentlichen

Quellen (sources.json):
  "menu_page": Webseite, auf der der Link zum aktuellen Menü-PDF steht (Link wechselt z.B. wöchentlich)
  "local_pdf": Beispiel-PDF im Repo
  "demo": true  → fiktiver Beispielbetrieb, wird auf der Seite als «Beispiel» markiert
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path

from extract import extract_pdf

HERE = Path(__file__).parent
WEB_DATA = HERE.parent / "web" / "data"
REVIEW_THRESHOLD = 0.6
INTERNAL_KEYS = {"local_pdf", "menu_page", "logo_url"}
LOGO_DIR = HERE.parent / "web" / "img" / "logos"
LAST_LOGO_ERROR = [""]


def previous_data() -> dict[str, dict]:
    """Zuletzt veröffentlichte Daten – Rückfall, falls eine Webseite gerade nicht erreichbar ist."""
    try:
        return {b["id"]: b for b in json.loads((WEB_DATA / "businesses.json").read_text())}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def drop_past_weeks(menus: list[dict], today: dt.date) -> list[dict]:
    """Menüs aus früheren Wochen nicht mehr zeigen (z.B. wenn das PDF nicht aktualisiert wurde)."""
    monday = (today - dt.timedelta(days=today.weekday())).isoformat()
    return [m for m in menus if m["date"] >= monday]


def shift_to_this_week(menus: list[dict], today: dt.date) -> list[dict]:
    """Beispielbetriebe: Menüs auf die aktuelle Woche schieben (gleicher Wochentag), damit sie nie veralten."""
    monday = today - dt.timedelta(days=today.weekday())
    out = {}
    for m in menus:
        d = monday + dt.timedelta(days=dt.date.fromisoformat(m["date"]).weekday())
        out.setdefault(d.isoformat(), {"date": d.isoformat(), "items": []})["items"].extend(m["items"])
    return sorted(out.values(), key=lambda m: m["date"])


def logo_for(s: dict, online: bool) -> str | None:
    """Pfad zum Logo (relativ zu web/) – frisch geladen oder bereits im Repo abgelegt."""
    if not re.fullmatch(r"[a-z0-9-]{1,80}", s["id"]):
        return None
    if online and s.get("logo_url"):
        from scrape import download_logo
        import contextlib, io
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                download_logo(s["logo_url"], LOGO_DIR, s["id"])
        except Exception as e:   # ein fehlendes Logo darf die Pipeline nicht stoppen
            buf.write(f"  Logo nicht geladen: {type(e).__name__}: {str(e)[:120]}")
        LAST_LOGO_ERROR[0] = buf.getvalue().strip().replace("%", "%25").replace("\n", " ")
        print(buf.getvalue(), end="")
    for ext in ("png", "jpg", "webp"):
        if (LOGO_DIR / f"{s['id']}.{ext}").exists():
            return f"img/logos/{s['id']}.{ext}"
    return None


def summary(biz: dict) -> str:
    """Kurze Zusammenfassung für das Protokoll (GitHub Actions zeigt '::notice' als Hinweis an)."""
    lines = []
    for m in biz["menus"]:
        lines.append(m["date"] + ": " + " | ".join(f"{i['title']} ({i['priceChf']})" for i in m["items"]))
    # Text aus dem PDF darf keine eigenen Workflow-Befehle erzeugen: % und Zeilenumbrüche maskieren
    lines = [l.replace("%", "%25").replace("\r", " ").replace("\n", " ") for l in lines]
    return "%0A".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--ohne-beispiele", action="store_true", help="fiktive Beispielbetriebe weglassen")
    args = ap.parse_args()
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    today = dt.date.today()
    sources = json.loads((HERE / "sources.json").read_text())
    prev = previous_data()
    out, review = [], []
    for s in sources:
        if s.get("demo") and args.ohne_beispiele:
            continue
        pdf_path, url, sha = None, None, None
        if s.get("menu_page"):
            if args.online:
                from scrape import find_menu_pdfs, download_pdf
                pdfs = find_menu_pdfs(s["menu_page"])
                if pdfs:
                    url = pdfs[0]
                    pdf_path, sha, _ = download_pdf(url, HERE / ".cache")
        elif s.get("local_pdf"):
            pdf_path = HERE / s["local_pdf"]
            url = s["local_pdf"]
            sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        if not pdf_path:
            old = prev.get(s["id"])
            if old and not old.get("demo"):
                logo = logo_for(s, args.online)
                if logo:
                    old["logo"] = logo
                old["menus"] = drop_past_weeks(old.get("menus", []), today)
                out.append(old)
                print(f"– {s['name']}: kein neues PDF geholt, letzte Daten bleiben ({len(old['menus'])} Tage)")
            else:
                print(f"– {s['name']}: kein PDF gefunden")
            if args.online and s.get("menu_page") and in_actions:
                print(f"::warning title={s['name']}::Kein Menü-PDF auf {s['menu_page']} gefunden oder geladen")
            continue
        menus, conf, _ = extract_pdf(str(pdf_path))
        if s.get("demo"):
            menus = shift_to_this_week(menus, today)
        elif s.get("menu_page"):
            menus = drop_past_weeks(menus, today)
        n = sum(len(m["items"]) for m in menus)
        print(f"✓ {s['name']}: {len(menus)} Tage, {n} Gerichte, Konfidenz {conf}")
        biz = {k: v for k, v in s.items() if not k.startswith("_") and k not in INTERNAL_KEYS}
        biz["source"] = {"type": "pdf_scrape", "url": url, "sha256": sha,
                         "fetchedAt": dt.datetime.now().isoformat(timespec="seconds"), "confidence": conf}
        biz["menus"] = menus
        logo = logo_for(s, args.online)
        if logo:
            biz["logo"] = logo
        if s.get("menu_page") and in_actions:
            level = "notice" if conf >= REVIEW_THRESHOLD else "warning"
            if s.get("logo_url"):
                print(f"::{'notice' if biz.get('logo') else 'warning'} title={s['name']} Logo::"
                      f"{biz.get('logo') or 'nicht geladen – Kategorie-Bild wird gezeigt. ' + LAST_LOGO_ERROR[0]}"
                      + (f" ({(HERE.parent / 'web' / biz['logo']).stat().st_size} Bytes)" if biz.get('logo') else ""))
            print(f"::{level} title={s['name']} (Konfidenz {conf})::{summary(biz) or 'keine Gerichte erkannt'}")
        (review if conf < REVIEW_THRESHOLD else out).append(biz)
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(out, ensure_ascii=False, indent=2)
    (WEB_DATA / "businesses.json").write_text(payload + "\n")
    (WEB_DATA / "businesses.js").write_text("window.LUNCH_DATA = " + payload + ";\n")  # funktioniert auch per file://
    (HERE / "review_queue.json").write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(out)} Betriebe veröffentlicht, {len(review)} zur Prüfung.")


if __name__ == "__main__":
    main()
