"""Test für das Wochen-PDF der Bäckerei Fleischli (drei Spalten). Das PDF wird hier mit reportlab nachgebaut,
mit dem Inhalt der echten Menükarte KW 50/2026 (Text so, wie pdfplumber ihn im echten PDF liest)."""
import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from extract import extract_pdf  # noqa: E402

COLS = (40, 230, 420)
DAYS = [
    ("MONTAG", [["Älplermagronen", "Rahmsauce, Speck, Kartoffeln, Käse,", "Röstzwiebeln"],
                ["Tomaten-Mozzarella-Ravioli", "Basilikumsauce, Reibkäse"], ["Kürbissuppe"]]),
    ("DIENSTAG", [["Rindsgeschnetzeltes", "Pfeffersauce, Spätzli, Rotkraut, Marroni"],
                  ["Massaman-Gemüsecurry", "Marinierter Tofu, Jasminreis,", "Pack Choy"], ["Erbsencrèmesuppe"]]),
    ("MITTWOCH", [["Pouletbrust", "Thymiansauce, Kartoffelgnocchi, Erbsen,", "Rüebli"],
                  ["Quorn-Stroganoff", "Paprikasauce, Quinoa Tricolore,", "Romanesco"], ["Gemüsecrèmesuppe"]]),
    ("DONNERSTAG", [["Trutengeschnetzeltes", "Champignonsauce, Wildreis, Gemüse-", "Symphonie"],
                    ["Waldpilzragout", "Kerbelsauce, Kräuterebly, Erbsen,", "Rüebli"], ["Bündner Gerstensuppe"]]),
    ("FREITAG", [["Rindsbraten", "Rotweinsauce, Kartoffelstock, Bohnen"],
                 ["Gemüselasagne", "hausgemacht, mit Tomatensauce"], ["Selleriecrèmesuppe"]]),
]


def make_pdf(path: str):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path, pagesize=A4)
    y = 800
    c.setFont("Helvetica-Bold", 20); c.drawString(40, y, "Menükarte"); y -= 20
    c.setFont("Helvetica", 9); c.drawString(40, y, "vom 7. bis 11. Dezember 2026"); y -= 30
    for x, t in zip(COLS, ("FLEISCH-MENÜ", "VEGETARISCHES MENÜ", "SUPPE")):
        c.drawString(x, y, t)
    y -= 14
    for x, t in zip(COLS, ("Fr. 17.20", "Fr. 15.20", "Fr. 7.90")):
        c.drawString(x, y, t)
    y -= 12
    c.drawString(COLS[2], y, "(3.5 dl, 1 Brötchen nach Wahl)"); y -= 26
    for day, cols in DAYS:
        c.drawString(40, y, day); y -= 14
        for i in range(max(len(x) for x in cols)):
            for x, lines in zip(COLS, cols):
                if i < len(lines):
                    c.drawString(x, y, lines[i])
            y -= 12
        y -= 14
    c.drawString(40, y, "Wir verwenden, wenn nicht anders deklariert, ausschliesslich Schweizer Fleisch.")
    c.drawString(450, y, "= vegetarisch = vegan")
    c.save()


class FleischliTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            p = str(Path(d) / "fleischli.pdf")
            make_pdf(p)
            cls.menus, cls.conf, _ = extract_pdf(p, ref=dt.date(2027, 3, 3), layout="fleischli")

    def test_tage(self):
        self.assertEqual([m["date"] for m in self.menus],
                         ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"])
        self.assertEqual(self.conf, 1.0)

    def test_spalten(self):
        fleisch, vegi, suppe = self.menus[0]["items"]
        self.assertEqual(fleisch["title"], "Älplermagronen")
        self.assertEqual(fleisch["description"], "Fleisch-Menü · Rahmsauce, Speck, Kartoffeln, Käse, Röstzwiebeln")
        self.assertEqual(fleisch["priceChf"], 17.2)
        self.assertEqual(vegi["title"], "Tomaten-Mozzarella-Ravioli")
        self.assertEqual(vegi["priceChf"], 15.2)
        self.assertIn("vegetarisch", vegi["tags"])
        self.assertEqual(suppe["title"], "Kürbissuppe")
        self.assertEqual(suppe["priceChf"], 7.9)

    def test_trennstrich(self):
        self.assertEqual(self.menus[3]["items"][0]["description"],
                         "Fleisch-Menü · Champignonsauce, Wildreis, Gemüse-Symphonie")


if __name__ == "__main__":
    unittest.main()
