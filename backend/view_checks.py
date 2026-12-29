"""Check that multi-view inputs contain distinct images."""
import io
from PIL import Image, ImageChops, ImageStat


def check_distinct(views):
    thumbnails = {}
    for name, data in views.items():
        with Image.open(io.BytesIO(data)) as image:
            thumbnails[name] = image.convert("RGB").resize((64, 64), Image.Resampling.LANCZOS)
    names = list(thumbnails)
    for i, first in enumerate(names):
        for second in names[i+1:]:
            diff = ImageChops.difference(thumbnails[first], thumbnails[second])
            if max(ImageStat.Stat(diff).mean) < 1.0:
                raise ValueError(f"{first} and {second} appear identical. Upload separate photos of the actual faces.")
