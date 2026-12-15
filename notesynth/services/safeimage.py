"""
Opening pictures people upload (18 Nov 2026, security fix).

Pillow, the picture library, can read dozens of formats, and most of its recent security bugs are in the rare ones
(TIFF, FlashPix, XBM, SPIDER, WMF, PCX ...). NoteSynth only ever needs everyday photos and screenshots, so every
picture is opened with ONLY these formats allowed - a file in any other format is refused before Pillow decodes it.
A picture claiming to be huge (a "decompression bomb": a small file that would unpack into billions of pixels) is
refused too.

Pillow 13 fixes the remaining known bugs, but Streamlit 1.63 (the interface) only works with Pillow below 13. When
Streamlit is upgraded (1.67 allows Pillow 13), upgrade Pillow with it.
"""
import io
import warnings

from PIL import Image

FORMATS = ("JPEG", "PNG", "WEBP", "GIF")      # photos, screenshots, pictures inside Word files
MAX_PIXELS = 50_000_000                        # ~8,700 x 5,800 - far above any phone camera


def open_image(src):
    """Open bytes or a file path as a picture. Raises an error for other formats or absurd sizes."""
    fp = io.BytesIO(src) if isinstance(src, (bytes, bytearray)) else src
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        im = Image.open(fp, formats=FORMATS)
    w, h = im.size
    if w * h > MAX_PIXELS or w <= 0 or h <= 0:
        raise ValueError("picture too large")
    return im
