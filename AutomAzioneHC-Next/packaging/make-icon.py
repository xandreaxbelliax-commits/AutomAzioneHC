"""Generate Windows multi-resolution icons from the high-resolution brand mark."""
from pathlib import Path
from PIL import Image, ImageFilter

root = Path(__file__).resolve().parent.parent
with Image.open(root / "assets" / "automazionehc-mark.png") as source:
    image = source.convert("RGBA")
alpha = image.getchannel("A")
bounds = alpha.point(lambda value: 255 if value > 12 else 0).getbbox()
if bounds:
    image = image.crop(bounds)
image.thumbnail((928, 928), Image.Resampling.LANCZOS)
master = Image.new("RGBA", (1024, 1024))
master.alpha_composite(image, ((1024 - image.width) // 2, (1024 - image.height) // 2))
sizes = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
variants = []
for size in sizes:
    small = master.resize((size, size), Image.Resampling.LANCZOS)
    if size <= 48:
        opacity = small.getchannel("A")
        small = small.filter(ImageFilter.UnsharpMask(radius=0.7, percent=115, threshold=2))
        small.putalpha(opacity)
    variants.append(small)
variants[-1].save(root / "packaging" / "automazionehc.ico", format="ICO",
                  sizes=[(size, size) for size in sizes], append_images=variants[:-1])
