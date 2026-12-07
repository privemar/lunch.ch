# Sicherheit

## Lücke melden
Bitte Sicherheitslücken **nicht** als öffentliches Issue melden, sondern privat über
GitHub: Reiter **Security → Report a vulnerability** in diesem Repository.
Wir antworten so schnell wie möglich.

## Was die Seite schützt
- Menüdaten (aus fremden PDFs) werden vor der Anzeige geprüft und HTML-sicher gemacht (Schutz vor XSS).
- Content-Security-Policy: Die Seite lädt Skripte nur vom eigenen Server; Schriften sind lokal gehostet.
- Keine Cookies, keine Anmeldung, kein Tracking. Der Standort wird nur im Browser verwendet und nirgends hingeschickt.
- Der Scraper hält robots.txt ein, folgt nur geprüften http(s)-Links zu öffentlichen Adressen,
  begrenzt Grösse, Zeit und Seitenzahl der PDFs.
- Bibliotheken: Leaflet 1.9.4 (lokal), Python-Pakete fest versioniert in `pipeline/requirements.txt`.
