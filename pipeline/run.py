"""Pipeline: Quellen lesen → PDF holen (lokal oder Webseite) → extrahieren → Daten für die Web-App schreiben.

  python3 run.py            # Offline-Demo mit den Beispiel-PDFs in sample_pdfs/
  python3 run.py --online   # echte Webseiten scrapen (nur mit Erlaubnis/robots.txt!)
"""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

from extract import extract_pdf

HERE = Path(__file__).parent
WEB_DATA = HERE.parent / "web" / "data"
REVIEW_THRESHOLD = 0.6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--online", action="store_true")
    args = ap.parse_args()
    sources = json.loads((HERE / "sources.json").read_text())
    out, review = [], []
    for s in sources:
        pdf_path, url, sha = None, None, None
        if args.online and s.get("website"):
            from scrape import find_menu_pdfs, download_pdf
            pdfs = find_menu_pdfs(s["website"])
            if pdfs:
                url = pdfs[0]
                pdf_path, sha, _ = download_pdf(url, HERE / ".cache")
        elif s.get("local_pdf"):
            pdf_path = HERE / s["local_pdf"]
            url = s["local_pdf"]
            sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        if not pdf_path:
            print(f"– {s['name']}: kein PDF gefunden")
            continue
        menus, conf, _ = extract_pdf(str(pdf_path))
        n = sum(len(m["items"]) for m in menus)
        print(f"✓ {s['name']}: {len(menus)} Tage, {n} Gerichte, Konfidenz {conf}")
        biz = {k: v for k, v in s.items() if not k.startswith("_") and k != "local_pdf"}
        biz["source"] = {"type": "pdf_scrape", "url": url, "sha256": sha,
                         "fetchedAt": dt.datetime.now().isoformat(timespec="seconds"), "confidence": conf}
        biz["menus"] = menus
        (review if conf < REVIEW_THRESHOLD else out).append(biz)
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(out, ensure_ascii=False, indent=2)
    (WEB_DATA / "businesses.json").write_text(payload)
    (WEB_DATA / "businesses.js").write_text("window.LUNCH_DATA = " + payload + ";\n")  # funktioniert auch per file://
    (HERE / "review_queue.json").write_text(json.dumps(review, ensure_ascii=False, indent=2))
    print(f"{len(out)} Betriebe veröffentlicht, {len(review)} zur Prüfung.")


if __name__ == "__main__":
    main()
