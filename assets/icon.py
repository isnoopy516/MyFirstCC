"""Programmatic tomato icon for system tray."""
from PIL import Image, ImageDraw


def create_icon(size=32):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    margin = size // 8
    draw.ellipse(
        [margin, margin, size - margin, size - margin],
        fill=(231, 76, 60, 255),  # tomato red
    )
    # Small green leaf on top
    leaf_margin = size // 3
    draw.ellipse(
        [leaf_margin, 0, size - leaf_margin, size // 4],
        fill=(46, 204, 113, 255),
    )
    return img
