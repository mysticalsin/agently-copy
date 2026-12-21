"""Small synthetic uploads used by both Playwright and the public gallery."""

from io import BytesIO


def pdf():
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.colors import HexColor
    out = BytesIO()
    c = Canvas(out, pagesize=(720, 474), invariant=True)
    c.setTitle("Field notes")
    c.setAuthor("Test")
    for day, rows in enumerate([(18, 22, 24, 41, 36, 28), (27, 34, 20, 42, 54, 23)], 1):
        c.setFillColor(HexColor("#f4f1eb"))
        c.rect(0, 0, 720, 474, fill=1, stroke=0)
        c.setFillColor(HexColor("#18473e"))
        c.setFont("Helvetica-Bold", 12)
        c.drawString(46, 426, "PINE RIDGE    /    FIELD NOTES")
        c.drawRightString(674, 426, f"0{day}")
        c.setFont("Times-Bold", 44)
        c.drawString(46, 345, "Trail entries" if day == 1 else "Lake entries")
        c.setFont("Helvetica", 15)
        c.drawString(46, 312, "Visitors by hour on a weekday in June.")
        for index, count in enumerate(rows):
            x = 48 + 108 * index
            peak = max(rows) == count
            c.setFillColor(HexColor("#9d4931" if peak else "#447464"))
            c.rect(x, 64, 80, count*3.5, fill=1, stroke=0)
            c.setFont("Helvetica-Bold", 14)
            c.drawCentredString(x + 40, 72 + count*3.5, str(count))
            c.setFont("Helvetica", 12)
            c.drawCentredString(x + 40, 43, f"{8+index}:00")
        c.showPage()
    c.save()
    return out.getvalue()


def word():
    from docx import Document
    doc = Document()
    doc.add_heading("Notes for the walking group", level=1)
    doc.add_paragraph("Please arrive at the trailhead ten minutes before the start.")
    doc.add_heading("Meeting points", level=2)
    table = doc.add_table(rows=0, cols=3)
    for row in [("Walk", "Time", "Meeting point"), ("Pine Ridge", "9 AM", "East gate"),
                ("Lakeside", "11 AM", "Boathouse")]:
        for col, value in zip(table.add_row().cells, row):
            col.text = value
    doc.add_heading("What to bring", level=2)
    doc.add_paragraph("Water and a packed lunch", style="List Bullet")
    doc.add_paragraph("A waterproof layer", style="List Bullet")
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def workbook():
    from openpyxl import Workbook
    book = Workbook()
    sheet = book.active
    sheet.title = "Weekend"
    sheet.append(["Trail", "Walkers", "Bikes", "Total"])
    for i, row in enumerate([("Pine Ridge", 37, 9), ("Lakeside", 26, 12),
                             ("Oakwood", 15, 3), ("Meadow", 29, 8)], 2):
        sheet.append([*row, f"=SUM(B{i}:C{i})"])
    sheet["A7"] = "Footpaths only"
    sheet["C7"] = "Bikes are not permitted"
    sheet["A9"] = "Hidden row"
    sheet.row_dimensions[9].hidden = True
    sheet["G3"] = "Hidden column"
    sheet.column_dimensions["G"].hidden = True
    second = book.create_sheet("Routes")
    second.append(["Route", "Open", "Distance (km)"])
    second.append(["Ridge", True, 4.5])
    second.append(["Creek", False, 3.1])
    third = book.create_sheet("Internal")
    third["A1"] = "Hidden sample sheet"
    third.sheet_state = "hidden"
    out = BytesIO()
    book.save(out)
    return out.getvalue()


def presentation():
    from pptx import Presentation
    from pptx.util import Inches
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(12), Inches(6.75)
    first = deck.slides.add_slide(deck.slide_layouts[0])
    first.shapes.title.text = "Exploring Pine Ridge"
    first.placeholders[1].text = "Walking group  /  Early summer"
    second = deck.slides.add_slide(deck.slide_layouts[6])
    for left, title, body in [(1, "Ridge trail", "4.5 kilometres\nMeet at the east gate."),
                              (6.5, "Lake path", "2.8 kilometres\nMeet at the boathouse.")]:
        block = second.shapes.add_textbox(Inches(left), Inches(2), Inches(4.8), Inches(2.5))
        block.text_frame.text = title + "\n\n" + body
    third = deck.slides.add_slide(deck.slide_layouts[6])
    third.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(1)).text_frame.text = "Departure times"
    table = third.shapes.add_table(3, 2, Inches(1), Inches(2), Inches(10), Inches(3)).table
    for i, row in enumerate((("Walk", "Start"), ("Pine Ridge", "9 AM"), ("Lakeside", "11 AM"))):
        for j, line in enumerate(row):
            table.cell(i, j).text = line
    third.notes_slide.notes_text_frame.text = "Remind everyone to bring a flask and a waterproof jacket."
    hidden = deck.slides.add_slide(deck.slide_layouts[0])
    hidden.shapes.title.text = "Unused draft"
    hidden._element.set("show", "0")
    out = BytesIO()
    deck.save(out)
    return out.getvalue()


def upload(name):
    data = {"xlsx": workbook, "pdf": pdf, "pptx": presentation, "docx": word,
            "csv": lambda: b'Header,Sample\n<b>Trail</b>,46\n'}[name.rpartition(".")[2]]
    return {"name": name, "mimeType": "application/octet-stream", "buffer": data()}


def sign(line="PINE RIDGE", detail="Meet at the East Gate"):
    from PIL import Image, ImageDraw, ImageFont
    page = Image.new("RGB", (1100, 480), "#18473e")
    draw = ImageDraw.Draw(page)
    draw.rounded_rectangle((14, 14, 1086, 466), 22, outline="#f4f1eb", width=6)
    draw.text((550, 170), line, font=ImageFont.load_default(108), fill="#f4f1eb", anchor="mm")
    draw.text((550, 315), detail, font=ImageFont.load_default(59), fill="#f4f1eb", anchor="mm")
    out = BytesIO()
    page.save(out, "PNG")
    return out.getvalue()


def scan():
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen.canvas import Canvas
    out = BytesIO()
    pdf = Canvas(out, pagesize=(660, 288), invariant=True)
    for raw in [sign(), sign("LAKE VIEW", "Meet at the West Pier")]:
        pdf.drawImage(ImageReader(BytesIO(raw)), 0, 0, 660, 288)
        pdf.showPage()
    pdf.save()
    return out.getvalue()
