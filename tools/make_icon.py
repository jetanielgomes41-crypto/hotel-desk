"""Draws the program icon (a door with a key card and the Eiger red record dot): no image file kept in the repository."""
import os
from PIL import Image, ImageDraw

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = 1024
RED, WHITE, GLACIER, SHADOW, BLACK = (255, 0, 0, 255), (255, 255, 255, 255), (184, 184, 184, 255), (77, 77, 77, 255), (0, 0, 0, 255)
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((40, 40, S - 40, S - 40), radius=200, fill=BLACK, outline=SHADOW, width=18)
d.rounded_rectangle((270, 190, 700, 860), radius=26, fill=WHITE)            # door
d.rectangle((270, 820, 700, 860), fill=GLACIER)
d.rounded_rectangle((600, 470, 650, 590), radius=20, fill=BLACK)            # handle
d.rounded_rectangle((560, 600, 860, 790), radius=28, fill=GLACIER, outline=BLACK, width=16)   # key card
d.rectangle((600, 640, 700, 680), fill=SHADOW)
d.ellipse((690, 150, 850, 310), fill=RED, outline=BLACK, width=22)
img.save(os.path.join(here, "icon.png"))
img.save(os.path.join(here, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.resize((192, 192)).save(os.path.join(here, "static", "icon-192.png"))
print("icon made")
