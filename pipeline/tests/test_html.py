"""Tests für Menüs, die als Text auf der Webseite stehen. Start: cd pipeline && python3 -m unittest discover tests"""
import datetime as dt
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from html_menus import parse_html  # noqa: E402
from scrape import find_menu_pdfs  # noqa: E402,F401  (Import prüft nur, dass scrape.py lädt)


def fixture(name: str) -> str:
    return (HERE / "fixtures" / name).read_text(encoding="utf-8")


class ZieglerTest(unittest.TestCase):
    def setUp(self):
        # Absichtlich ein anderes "heute": die Woche muss aus der Seite kommen («WOCHE 50 | 07. bis 12. Dezember»).
        self.menus, self.conf = parse_html("ziegler", fixture("ziegler_kw50.html"), dt.date(2027, 3, 3))

    def test_tage(self):
        self.assertEqual([m["date"] for m in self.menus],
                         ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12"])
        self.assertEqual(self.conf, 1.0)

    def test_gerichte(self):
        mo = [i["title"] for i in self.menus[0]["items"]]
        self.assertEqual(mo[0], "Kutteln an Tomatensauce")
        self.assertIn("Kartoffelgratin, Butterreis", mo)
        self.assertIsNone(self.menus[0]["items"][0]["priceChf"])
        self.assertIn("fisch", self.menus[0]["items"][2]["tags"])   # Spaghetti Salmone

    def test_ohne_woche_nichts(self):
        html = fixture("ziegler_kw50.html").replace("WOCHE 50 | 07. bis 12. Dezember 2026", "Mittagsbuffet")
        self.assertEqual(parse_html("ziegler", html, dt.date(2026, 12, 8)), ([], 0.0))


class PanoramaTest(unittest.TestCase):
    def setUp(self):
        self.menus, self.conf = parse_html("panorama", fixture("panorama_kw50.html"), dt.date(2027, 3, 3))

    def test_daten_aus_seite(self):
        self.assertEqual([m["date"] for m in self.menus], ["2026-12-07", "2026-12-08", "2026-12-11"])

    def test_fleisch_und_vegi(self):
        fleisch, vegi = self.menus[0]["items"]
        self.assertEqual(fleisch["title"], "Saftiger Hackbraten mit hausgemachtem Kartoffelgratin & Bratensauce")
        self.assertEqual(fleisch["description"], "mit Gemüsecremesuppe")
        self.assertEqual(fleisch["priceChf"], 15.5)
        self.assertIn("fleisch", fleisch["tags"])
        self.assertEqual(vegi["priceChf"], 14.5)
        self.assertTrue(vegi["description"].startswith("Vegi-Menü"))
        self.assertIn("vegetarisch", vegi["tags"])
        self.assertNotIn("fleisch", vegi["tags"])

    def test_freitag_waehen(self):
        fr = self.menus[-1]["items"]
        self.assertEqual([i["priceChf"] for i in fr], [5.5, 8.8])
        self.assertNotIn("fleisch", fr[0]["tags"])
        self.assertNotIn("vegetarisch", fr[1]["tags"])   # keine Fleisch/Vegi-Aufteilung an diesem Tag


class ArnoldTest(unittest.TestCase):
    def test_woche_vom_abruftag(self):
        menus, conf = parse_html("arnold", fixture("arnold.html"), dt.date(2026, 12, 9))   # Mittwoch
        self.assertEqual([m["date"] for m in menus],
                         ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"])
        self.assertEqual(conf, 1.0)
        mo = menus[0]["items"]
        self.assertEqual(mo[0]["title"], "Schweinsbraten mit Teigwaren und Bohnen")
        self.assertEqual(mo[0]["priceChf"], 17.5)
        self.assertNotIn("salat", mo[0]["tags"])
        self.assertEqual(mo[1]["description"], "Wochenmenü inkl. Menüsalat")
        fr = [i["title"] for i in menus[4]["items"]]
        # Wochenmenü = Freitagsmenü → nicht doppelt; Freitagsfisch kommt dazu
        self.assertEqual(fr, ["Hackbraten mit Kartoffelgratin und frische Rüebli", "Lachssteak auf Gemüse"])

    def test_wochenende_nichts(self):
        # Ohne Datum auf der Seite ist am Wochenende unklar, welche Woche gemeint ist → letzte Daten bleiben
        self.assertEqual(parse_html("arnold", fixture("arnold.html"), dt.date(2026, 12, 13)), ([], 0.0))


if __name__ == "__main__":
    unittest.main()
