# Lunch.ch – Prototyp

Mittagsmenüs in der Nähe finden: Standort abfragen, Karte oder Liste, alle Menüs im gleichen Format.
**Erster echter Betrieb: Hüppin Metzg (Zürich-Oerlikon).** Die übrigen Betriebe sind fiktive Beispieldaten und auf der Seite als «Beispiel» markiert.

## Starten
```bash
cd pipeline && python3 gen_sample_pdfs.py && python3 run.py   # Beispiel-PDFs erzeugen + extrahieren
cd ../web && python3 -m http.server 8000                      # dann http://localhost:8000 öffnen
```
`web/index.html` lässt sich auch direkt per Doppelklick öffnen (Standortabfrage braucht aber http/https).
Benötigt: Python 3.10+, `pip install -r pipeline/requirements.txt`. Sicherheit: siehe [SECURITY.md](SECURITY.md).

## Aufbau
| Teil | Datei | Was es macht |
|---|---|---|
| Einheitliches Format | `schema/menu.schema.json` | Betrieb, Standort, Quelle (+Konfidenz), Menüs pro Tag mit Titel, Beschreibung, Preis CHF, Tags |
| Web-App | `web/` | Design „nostalgisch“ (rot-weisse Karo-Tischdecke, Speisekarten-Look). Leaflet + CARTO/OpenStreetMap, Karte/Liste, Standort, Umkreis, Tag, Kategorie- und Ernährungsfilter. Bilder mit Higgsfield erzeugt (noch per URL verlinkt). Altes Design: `web-alt-v1/`, Vorschläge: `design-vorschlaege/` |
| Quellen | `pipeline/sources.json` | Betriebe mit Webseite bzw. PDF |
| Scraper | `pipeline/scrape.py` | Prüft robots.txt, eigener User-Agent, max. 1 Anfrage/s, findet PDF-Links per Stichwort, ETag/SHA-256 gegen Doppelverarbeitung |
| Extraktion | `pipeline/extract.py` | PDF-Text → Tage, Gerichte, Preise, Tags; Konfidenzwert |
| Ablauf | `pipeline/run.py` | Holen → Extrahieren → `web/data/businesses.json`; tiefe Konfidenz → `review_queue.json` statt online |

Die Extraktion erkennt heute drei typische Layouts (Wochentag-Überschriften, Tabelle, kompakte Zeilen).
Für eingescannte oder frei gestaltete PDFs ist Stufe 2 vorgesehen: OCR und/oder ein KI-Modell, das direkt JSON
im Schema liefert, danach manuelle Prüfung.

## Ausbauplan (schon im Design berücksichtigt)
1. **PDF-Links einpflegen** – Admin-Formular „Betrieb + PDF-URL hinzufügen“; Quelle `pdf_link_added`.
   Datenbank (z.B. PostgreSQL + PostGIS) ersetzt `sources.json`, Scraper läuft täglich/wöchentlich per Cronjob.
2. **Self-Service für Betriebe** – Login für Restaurants, Menüs direkt in Felder eintragen (Quelle `self_service`,
   Konfidenz 1). Daraus automatisch ein **PDF in wählbarer Vorlage/Schrift** erzeugen (z.B. HTML-Vorlage → PDF),
   mit fixer URL wie `lunch.ch/m/<betrieb>/aktuell.pdf` bzw. Einbettungs-Widget, das der Betrieb auf seiner
   Webseite verlinkt – der Link bleibt gleich, der Inhalt wird jede Woche aktualisiert.
3. Später: Öffnungszeiten live („jetzt offen“), Favoriten, Allergene, Push „Menü des Tages“.

## Rechtliches / Fairness beim Scraping
robots.txt wird immer geprüft; wo nicht erreichbar, wird nicht gescrapt. Nutzungsbedingungen beachten.
Empfehlung: Betriebe vorab informieren/Opt-in einholen und Opt-out anbieten – das ist zugleich der Einstieg in den Self-Service.

## Online-Version (GitHub Pages)

Bei jedem Push auf `main` veröffentlicht `.github/workflows/pages.yml` die Seite:
`web/` wird zur Startseite, die Designvorschläge liegen unter `/design-vorschlaege/`.
Die Bilder liegen im Repo (`web/img/`, `design-vorschlaege/shared/img/`), die Schriften in `web/fonts/`.
Einmalig nötig: unter *Settings → Pages → Source* „GitHub Actions“ wählen.

Live: https://privemar.github.io/lunch.ch/

### Automatische Menü-Aktualisierung
Derselbe Workflow läuft zusätzlich nach Zeitplan (Mo–Fr früh morgens und gegen 10 Uhr, Sonntagabend).
Dabei holt `pipeline/run.py --online` für jeden echten Betrieb (`menu_page` in `sources.json`) den aktuellen
PDF-Link von dessen Webseite, liest das PDF aus und veröffentlicht die Seite neu. Menüs aus vergangenen
Wochen werden ausgeblendet. Manuell auslösen: *Actions → Website veröffentlichen → Run workflow*.
Hinweis: GitHub pausiert Zeitpläne in Repos ohne Aktivität während 60 Tagen; dann im Actions-Tab wieder aktivieren.

**Neuen Betrieb hinzufügen:** Eintrag in `pipeline/sources.json` mit `menu_page` (Seite mit dem PDF-Link),
Adresse und Koordinaten (z.B. von map.geo.admin.ch). **Logo** (mit Einverständnis des Betriebs):
entweder Datei als `web/img/logos/<id>.png` (oder .jpg/.webp) ablegen, oder `logo_url` angeben – dann wird es
beim Veröffentlichen geladen, sofern robots.txt das erlaubt. Bei Pull Requests prüft
`.github/workflows/pipeline-test.yml` die Auslese mit dem echten PDF und zeigt das Ergebnis als Hinweis an.
