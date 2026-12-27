# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow"]
# ///
"""Draws the icon of the Mac app: a tactics board, no club.

uv run scripts/mac/draw_icon.py scripts/mac/icon.icns
uv run scripts/mac/draw_icon.py server/src/cotrainer/icon.ico
"""
import sys
from PIL import Image, ImageDraw

S = 2048
image = Image.new("RGBA", (S, S))
draw = ImageDraw.Draw(image)
EDGE, LINE = 200, 26  # macOS icons keep a margin around the rounded square
GRASS, DARK, WHITE, GOLD = "#1f7a4d", "#17633d", "#f4f7f2", "#ffc83d"

mask = Image.new("L", (S, S))
ImageDraw.Draw(mask).rounded_rectangle((EDGE, EDGE, S - EDGE, S - EDGE), 370, fill=255)
board = Image.new("RGBA", (S, S), GRASS)
stripes = ImageDraw.Draw(board)
width = (S - 2 * EDGE) / 6
for i in range(0, 6, 2):
    stripes.rectangle((EDGE + i * width, 0, EDGE + (i + 1) * width, S), fill=DARK)
image.paste(board, mask=mask)

inner = EDGE + 150
draw.rounded_rectangle((inner, inner, S - inner, S - inner), 60, outline=WHITE, width=LINE)
draw.line((inner, S / 2, S - inner, S / 2), fill=WHITE, width=LINE)
draw.circle((S / 2, S / 2), 230, outline=WHITE, width=LINE)

# A run from the own half into the box, past two opponents.
points = [(640 + 760 * t, 1480 - 960 * t + 330 * (4 * t * (1 - t)) * (0.5 - t) * 2) for t in (i / 60 for i in range(61))]
draw.line(points[6:-3], fill=GOLD, width=56, joint="curve")
draw.polygon([(1475, 430), (1445, 660), (1270, 520)], fill=GOLD)
draw.circle((640, 1480), 125, fill=GOLD)
for x, y in ((700, 760), (1370, 1230)):
    draw.line((x - 90, y - 90, x + 90, y + 90), fill=WHITE, width=56)
    draw.line((x - 90, y + 90, x + 90, y - 90), fill=WHITE, width=56)

image.resize((1024, 1024), Image.LANCZOS).save(sys.argv[1])
