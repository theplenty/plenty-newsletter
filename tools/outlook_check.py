"""Render the paste version the way Outlook for Windows does (it uses Word's engine).

Run from the project root:  python tools/outlook_check.py 2026-11 <scratch_dir>
Needs Word installed plus the pywin32, PyMuPDF and Pillow packages.
Writes preview/<issue>-outlook.png (the pages side by side) and prints the mail width and
the fonts Word used. Thin light slivers at the edges of dark buttons are a PDF-export
artefact; they are not there in Word's web layout, which is what Outlook shows.
"""
import collections
import io
import os
import sys

import pymupdf
import win32com.client as wc
from PIL import Image

ISSUE = sys.argv[1] if len(sys.argv) > 1 else "2026-11"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRATCH = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(ROOT, "preview")
BASE = "https://theplenty.github.io/plenty-newsletter/%s/" % ISSUE

frag = io.open(os.path.join(ROOT, ISSUE, "balsong.html"), encoding="utf-8").read()
assert "<!--" not in frag, "balsong strips conditional comments, so the paste version must not rely on them"
local = "file:///" + os.path.join(ROOT, ISSUE).replace(os.sep, "/") + "/"
html = os.path.join(SCRATCH, "_outlook_check.html")
pdf = os.path.join(SCRATCH, "_outlook_check.pdf")
with io.open(html, "w", encoding="utf-8") as f:
    f.write('<html><head><meta http-equiv="Content-Type" content="text/html; charset=utf-8"></head><body>%s</body></html>'
            % frag.replace(BASE, local))

word = wc.DispatchEx("Word.Application")
word.Visible = False
word.DisplayAlerts = 0
try:
    doc = word.Documents.Open(html, False, True)
    ps = doc.PageSetup
    ps.PageWidth, ps.PageHeight = 720, 1500          # points
    ps.LeftMargin = ps.RightMargin = ps.TopMargin = ps.BottomMargin = 20
    doc.ExportAsFixedFormat(pdf, 17)
    doc.Close(0)
finally:
    word.Quit()

pages, fonts, width = [], collections.Counter(), 0
for page in pymupdf.open(pdf):
    fills = [d["rect"] for d in page.get_drawings()
             if d.get("fill") and d["rect"].width > 300 and tuple(round(c, 2) for c in d["fill"]) != (1.0, 1.0, 1.0)]
    x0, x1 = min(r.x0 for r in fills), max(r.x1 for r in fills)
    y1 = min(page.rect.height, max(r.y1 for r in fills) + 8)
    width = max(width, round((x1 - x0) * 96 / 72))
    pm = page.get_pixmap(dpi=96, clip=pymupdf.Rect(x0 - 8, 0, x1 + 8, y1))
    pages.append(Image.frombytes("RGB", (pm.width, pm.height), pm.samples))
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                fonts[span["font"]] += len(span["text"].strip())

sheet = Image.new("RGB", (sum(p.width for p in pages), max(p.height for p in pages)), "white")
x = 0
for p in pages:
    sheet.paste(p, (x, 0))
    x += p.width
out = os.path.join(ROOT, "preview", "%s-outlook.png" % ISSUE)
sheet.save(out)
print("mail width in Outlook:", width, "px (should be 640)")
print("fonts:", dict(fonts))
print("saved", out, sheet.size)
