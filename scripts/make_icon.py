"""
Generate a crisp multi-size Windows icon (assets/icon.ico) using Pillow.
"""

from pathlib import Path
from PIL import Image, ImageDraw

OUT_PATH = Path(__file__).resolve().parent.parent / "assets" / "icon.ico"


def make_icon() -> Path:
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded indigo document card
    draw.rounded_rectangle(
        [24, 16, 192, 232],
        radius=28,
        fill=(79, 70, 229, 255),
    )
    # Soft top highlight
    draw.rounded_rectangle(
        [24, 16, 192, 92],
        radius=28,
        fill=(99, 102, 241, 255),
    )
    draw.rectangle([24, 60, 192, 92], fill=(99, 102, 241, 255))

    # Text lines inside document
    draw.rounded_rectangle([54, 64, 162, 82], radius=9, fill=(224, 231, 255, 255))
    draw.rounded_rectangle([54, 106, 150, 122], radius=8, fill=(199, 210, 254, 255))
    draw.rounded_rectangle([54, 140, 134, 156], radius=8, fill=(199, 210, 254, 255))
    draw.rounded_rectangle([54, 174, 118, 190], radius=8, fill=(165, 180, 252, 255))

    # Emerald check badge
    cx, cy, r = 184, 188, 56
    draw.ellipse(
        [cx - r, cy - r, cx + r, cy + r],
        fill=(16, 185, 129, 255),
        outline=(255, 255, 255, 255),
        width=12,
    )
    # White checkmark
    draw.line(
        [(cx - 24, cy + 2), (cx - 6, cy + 20), (cx + 26, cy - 16)],
        fill=(255, 255, 255, 255),
        width=14,
        joint="curve",
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    img.save(
        OUT_PATH,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )
    print(f"[make_icon] Saved {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")
    return OUT_PATH


if __name__ == "__main__":
    make_icon()
