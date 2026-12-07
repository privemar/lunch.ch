"""Tests für die PDF-Auslese. Start: cd pipeline && python3 -m unittest discover tests"""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from extract import parse_text, week_of  # noqa: E402

# Text, wie er im Wochenplan der Hüppin Metzg (KW 50/2026) steht
HUEPPIN_KW50 = """
HÜPPIN
„äs hät solang‘s hät“ ab 11:45 Uhr erhältlich
Vom 7. bis 11. Dezember 2026
Täglich erhältlich:
unser beliebter hausgemachter Rindshamburger Fr. 8.50
Vegane Kürbissuppe 4 dl Fr. 9.00
Montag
Appenzeller Brätschnitzel mit Saucenkartoffeln CHF 15.—
Tageshit: Warmer Bauernschüblig mit Kartoffelsalat CHF 10.—
Dienstag
Poulet Involtini mit Trockenreis CHF 15.—
Tageshit: Rindstatar mit Toast CHF 13.—
Mittwoch
Schweins Cordon-bleu mit Penne Napoli CHF 15.—
Tageshit: Heisser Schinken mit Kartoffelsalat CHF 10.—
Donnerstag
Geschmorte Rindsbäckchen mit Kartoffelstock CHF 15.—
Tageshit: Rindshamburger „hausgemacht“ mit Coleslaw CHF 8.50
Freitag
Spaghetti Bolognese mit Tagessalat CHF 15.—
Tageshit: Roastbeef-Sandwich *Rindsentrecôte* CHF 8.—
Wir verwenden ausschliesslich Schweizer Fleisch für unsere Gerichte. Ausnahmen sind deklariert.
Deklaration Brot: GOLD Bürli / Hamburger Bun hergestellt in Lichtenstein / Baguette hergestellt in Frankreich
"""


class HueppinTest(unittest.TestCase):
    def setUp(self):
        # Absichtlich eine andere Woche als "heute": das Datum muss aus dem PDF kommen.
        self.menus, self.conf = parse_text(HUEPPIN_KW50, ref=dt.date(2027, 3, 3))

    def test_woche_aus_pdf(self):
        self.assertEqual(week_of(HUEPPIN_KW50), dt.date(2026, 12, 7))
        self.assertEqual([m["date"] for m in self.menus],
                         ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"])

    def test_gerichte_und_preise(self):
        mo = self.menus[0]["items"]
        titles = [i["title"] for i in mo]
        self.assertEqual(titles[0], "Appenzeller Brätschnitzel mit Saucenkartoffeln")
        self.assertEqual(mo[0]["priceChf"], 15.0)
        self.assertEqual(titles[1], "Warmer Bauernschüblig mit Kartoffelsalat")
        self.assertEqual(mo[1]["description"], "Tageshit")
        self.assertEqual(mo[1]["priceChf"], 10.0)
        self.assertEqual(len(mo), 4)   # Menü, Tageshit, 2 × täglich
        fr = self.menus[4]["items"]
        self.assertEqual(fr[1]["priceChf"], 8.0)
        self.assertEqual(self.menus[3]["items"][1]["priceChf"], 8.5)

    def test_taeglich(self):
        for m in self.menus:
            t = [i["title"] for i in m["items"]]
            self.assertIn("Unser beliebter hausgemachter Rindshamburger", t)
            self.assertIn("Vegane Kürbissuppe 4 dl", t)
        soup = [i for i in self.menus[0]["items"] if "Kürbis" in i["title"]][0]
        self.assertEqual(soup["priceChf"], 9.0)
        self.assertIn("vegan", soup["tags"])

    def test_fusszeile_nicht_als_beschreibung(self):
        for m in self.menus:
            for i in m["items"]:
                self.assertNotIn("Schweizer Fleisch", i["description"])
                self.assertNotIn("Deklaration", i["description"])

    def test_konfidenz(self):
        self.assertGreaterEqual(self.conf, 0.9)


class BeispielPdfTest(unittest.TestCase):
    def test_beispiel_pdfs_weiterhin_lesbar(self):
        from extract import extract_pdf
        pdfs = sorted((Path(__file__).resolve().parent.parent / "sample_pdfs").glob("*.pdf"))
        self.assertTrue(pdfs)
        for p in pdfs:
            menus, conf, _ = extract_pdf(str(p))
            self.assertTrue(menus, p.name)
            self.assertGreaterEqual(conf, 0.6, p.name)


if __name__ == "__main__":
    unittest.main()
