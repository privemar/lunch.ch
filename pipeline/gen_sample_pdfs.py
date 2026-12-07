"""Erzeugt fiktive Menü-PDFs in drei typischen Layouts (für Tests der Extraktion).
Layout A: Wochentag-Überschriften + Gerichte mit 'CHF xx.xx'
Layout B: Tabelle Tag | Menü | Preis
Layout C: Kompakte Zeilen 'Mo 23.11.  Gericht ...  14.50'
"""
import datetime as dt
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors

OUT = Path(__file__).parent / "sample_pdfs"
OUT.mkdir(exist_ok=True)
ss = getSampleStyleSheet()
today = dt.date.today()
monday = today - dt.timedelta(days=today.weekday())
DAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag"]
def d(i): return monday + dt.timedelta(days=i)

def layout_a(fn, title, menu):
    story = [Paragraph(title, ss["Title"]),
             Paragraph(f"Wochenmenü {d(0):%d.%m.} – {d(4):%d.%m.%Y}", ss["Heading2"])]
    for i, dishes in enumerate(menu):
        story.append(Paragraph(f"{DAYS[i]}, {d(i):%d.%m.}", ss["Heading3"]))
        for t, desc, p in dishes:
            story.append(Paragraph(f"{t} ........ CHF {p:.2f}", ss["Normal"]))
            if desc: story.append(Paragraph(desc, ss["Italic"]))
    story.append(Spacer(1, 12)); story.append(Paragraph("Alle Preise inkl. MwSt. Auch zum Mitnehmen.", ss["Normal"]))
    SimpleDocTemplate(str(OUT / fn), pagesize=A4).build(story)

def layout_b(fn, title, menu):
    rows = [["Tag", "Menü", "Preis"]]
    for i, dishes in enumerate(menu):
        for t, desc, p in dishes:
            rows.append([f"{DAYS[i][:2]} {d(i):%d.%m.}", t + (f" – {desc}" if desc else ""), f"Fr. {p:.2f}"])
    tbl = Table(rows, colWidths=[70, 320, 60])
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.beige)]))
    SimpleDocTemplate(str(OUT / fn), pagesize=A4).build([Paragraph(title, ss["Title"]), Paragraph("Mittagstisch diese Woche", ss["Heading2"]), tbl])

def layout_c(fn, title, menu):
    story = [Paragraph(title, ss["Title"]), Paragraph("Tagesmenüs", ss["Heading2"])]
    for i, dishes in enumerate(menu):
        for t, desc, p in dishes:
            story.append(Paragraph(f"{DAYS[i][:2]} {d(i):%d.%m.}&nbsp;&nbsp; {t}{(' (' + desc + ')') if desc else ''}&nbsp;&nbsp; {p:.2f}", ss["Normal"]))
    SimpleDocTemplate(str(OUT / fn), pagesize=A4).build(story)

layout_a("sonnenkorn_wochenmenue.pdf", "Bäckerei Sonnenkorn", [
    [("Kürbissuppe mit Kernen und Brot", "vegetarisch", 9.50), ("Sandwich Schinken-Käse", "", 7.80)],
    [("Quiche Lorraine mit Salat", "", 13.50), ("Gemüsewähe", "vegetarisch", 11.00)],
    [("Linsensuppe", "vegan", 9.50), ("Laugen-Sandwich Lachs", "Fisch", 9.20)],
    [("Käsewähe mit Blattsalat", "vegetarisch", 12.50)],
    [("Apfelwähe & Kaffee", "Dessert", 8.50), ("Thon-Baguette", "", 8.90)],
])
layout_b("zuckerhut_mittag.pdf", "Konditorei Zuckerhut", [
    [("Pastetli mit Brätkügeli", "", 18.50)],
    [("Spinat-Ricotta-Tarte", "vegetarisch", 16.50)],
    [("Gerstensuppe & Mini-Salat", "", 14.00)],
    [("Lachs-Quiche", "Fisch", 17.50)],
    [("Älplermagronen mit Apfelmus", "vegetarisch", 17.00)],
])
layout_a("limmatblick_wochenkarte.pdf", "Restaurant Limmatblick", [
    [("Zürcher Geschnetzeltes mit Rösti", "Fleisch", 26.50), ("Gemüsecurry mit Reis", "vegan", 21.00)],
    [("Rindsragout mit Polenta", "Fleisch", 24.00), ("Pilzrisotto", "vegetarisch", 22.00)],
    [("Egli-Filet mit Salzkartoffeln", "Fisch", 27.50), ("Falafel-Bowl", "vegan", 20.50)],
    [("Cordon bleu mit Pommes", "Fleisch", 25.50), ("Käsespätzle", "vegetarisch", 21.50)],
    [("Fish & Chips", "Fisch", 23.00), ("Randen-Salat mit Ziegenkäse", "vegetarisch glutenfrei", 19.50)],
])
layout_c("kreis5_tagesmenue.pdf", "Beck im Kreis 5", [
    [("Hummus-Sandwich", "vegan", 8.50)], [("Tomatensuppe", "vegan", 8.00)],
    [("Focaccia Mozzarella", "vegetarisch", 9.00)], [("Pouletsalat", "glutenfrei", 12.50)],
    [("Börek Spinat", "vegetarisch", 7.50)],
])
layout_b("huber_mittagstisch.pdf", "Metzgerei Huber", [
    [("Fleischkäse mit Kartoffelsalat", "Fleisch", 12.50)], [("Bratwurst mit Zwiebelsauce", "Fleisch", 13.00)],
    [("Hackbraten mit Kartoffelstock", "Fleisch", 14.50)], [("Schweinsschnitzel mit Nudeln", "Fleisch", 15.50)],
    [("Hamburger hausgemacht", "Fleisch", 14.00)],
])
layout_c("gleis_lunch.pdf", "Café Gleis Wiedikon", [
    [("Bowl Quinoa-Süsskartoffel", "vegan glutenfrei", 16.50)], [("Bagel Frischkäse-Lachs", "Fisch", 12.00)],
    [("Shakshuka mit Brot", "vegetarisch", 15.00)], [("Caesar Salad", "", 15.50)],
    [("Pasta Pesto", "vegetarisch", 14.50)],
])
print("PDFs erzeugt in", OUT)
