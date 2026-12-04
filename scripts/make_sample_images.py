"""Build the demo images in samples/.

Each scene has an original plus edited copies that mimic how images get
reposted (crops, screenshots, meme captions, recompression).

    python scripts/make_sample_images.py            # keep existing originals
    python scripts/make_sample_images.py --fresh    # regenerate placeholder originals

To use your own photos, save them as samples/images/<scene>_original.jpg
(scenes: sunset, city, forest) and run the script again. Only the edited
copies are rebuilt; your originals are left alone.
"""

from __future__ import annotations

import argparse
import os

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES = os.path.join(ROOT, "samples", "images")
QUERIES = os.path.join(ROOT, "samples", "queries")
SIZE = (640, 480)
RNG = np.random.default_rng(7)


# --- placeholder originals -------------------------------------------------

def _gradient(top, bottom, size=SIZE) -> Image.Image:
    w, h = size
    t = np.linspace(0.0, 1.0, h)[:, None, None]
    arr = (1 - t) * np.array(top, float) + t * np.array(bottom, float)
    return Image.fromarray(np.repeat(arr, w, axis=1).astype(np.uint8))


def _grain(image: Image.Image, amount: float = 6.0) -> Image.Image:
    arr = np.asarray(image).astype(float)
    arr += RNG.normal(0, amount, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def make_sunset() -> Image.Image:
    img = _gradient((255, 150, 60), (120, 40, 110))
    d = ImageDraw.Draw(img)
    d.ellipse((380, 150, 500, 270), fill=(255, 225, 120))
    d.rectangle((0, 300, 640, 480), fill=(40, 30, 80))
    for i in range(14):  # sun reflection on water
        y = 310 + i * 12
        half = 60 - i * 3
        d.rectangle((440 - half, y, 440 + half, y + 4), fill=(255, 190, 110))
    d.polygon([(0, 300), (90, 230), (170, 280), (260, 210), (330, 300)], fill=(30, 20, 50))
    d.line([(60, 120), (75, 112), (90, 120)], fill=(30, 20, 40), width=3)
    d.line([(110, 95), (122, 88), (134, 95)], fill=(30, 20, 40), width=3)
    return _grain(img)


def make_city() -> Image.Image:
    img = _gradient((10, 20, 60), (40, 50, 100))
    d = ImageDraw.Draw(img)
    d.ellipse((520, 40, 580, 100), fill=(235, 235, 210))
    x = 0
    while x < 640:
        w = int(RNG.integers(50, 95))
        h = int(RNG.integers(140, 360))
        top = 480 - h
        d.rectangle((x, top, x + w - 4, 480), fill=(20, 22, 35))
        for wy in range(top + 10, 470, 18):
            for wx in range(x + 6, x + w - 12, 14):
                if RNG.random() < 0.55:
                    d.rectangle((wx, wy, wx + 7, wy + 9), fill=(250, 210, 90))
        x += w
    return _grain(img, 4.0)


def make_forest() -> Image.Image:
    img = _gradient((170, 215, 235), (90, 150, 80))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 380, 640, 480), fill=(70, 110, 50))
    d.polygon([(280, 480), (360, 480), (330, 380), (310, 380)], fill=(160, 130, 90))
    for _ in range(26):
        cx = int(RNG.integers(0, 640))
        base = int(RNG.integers(330, 420))
        h = int(RNG.integers(120, 230))
        half = h // 3
        shade = int(RNG.integers(40, 90))
        d.rectangle((cx - 5, base, cx + 5, base + 25), fill=(90, 60, 30))
        d.polygon([(cx - half, base), (cx + half, base), (cx, base - h)], fill=(20, shade + 40, 30))
    return _grain(img)


def make_abstract() -> Image.Image:
    img = Image.new("RGB", SIZE, (245, 245, 240))
    d = ImageDraw.Draw(img)
    for i in range(0, 640, 40):
        d.line([(i, 0), (i, 480)], fill=(220, 220, 215))
    d.rectangle((60, 60, 260, 200), fill=(230, 60, 90))
    d.ellipse((330, 90, 560, 320), fill=(40, 160, 200))
    d.polygon([(120, 420), (260, 250), (400, 420)], fill=(250, 200, 40))
    return img


ORIGINALS = {"sunset": make_sunset, "city": make_city, "forest": make_forest}


# --- repost edits ----------------------------------------------------------

def _font(size: int):
    for name in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def crop_repost(img: Image.Image) -> Image.Image:
    w, h = img.size
    return img.crop((int(w * 0.08), int(h * 0.08), int(w * 0.94), int(h * 0.94))).resize(img.size)


def screenshot(img: Image.Image) -> Image.Image:
    """Downscale and frame with phone-style status/nav bars."""
    w, h = img.size
    small = img.resize((int(w * 0.85), int(h * 0.85)))
    frame = Image.new("RGB", (w, h), (18, 18, 18))
    frame.paste(small, ((w - small.width) // 2, (h - small.height) // 2))
    d = ImageDraw.Draw(frame)
    d.text((12, 6), "9:41", fill=(230, 230, 230), font=_font(14))
    return ImageEnhance.Brightness(frame.filter(ImageFilter.GaussianBlur(0.8))).enhance(1.05)


def meme(img: Image.Image, text: str) -> Image.Image:
    out = img.copy()
    d = ImageDraw.Draw(out)
    font = _font(24)
    box = d.textbbox((0, 0), text, font=font)
    x = (out.width - (box[2] - box[0])) // 2
    d.text((x, 14), text, font=font, fill="white", stroke_width=3, stroke_fill="black")
    return out


def save(img: Image.Image, folder: str, name: str, quality: int = 90) -> None:
    path = os.path.join(folder, name)
    img.convert("RGB").save(path, quality=quality)
    print(f"  {os.path.relpath(path, ROOT)}")


def load_or_make(scene: str, fresh: bool) -> Image.Image:
    path = os.path.join(IMAGES, f"{scene}_original.jpg")
    if os.path.isfile(path) and not fresh:
        with Image.open(path) as image:
            return image.convert("RGB")
    save(ORIGINALS[scene](), IMAGES, f"{scene}_original.jpg", quality=92)
    with Image.open(path) as image:  # derive edits from the saved file so reruns are identical
        return image.convert("RGB")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fresh", action="store_true", help="regenerate placeholder originals")
    args = parser.parse_args()
    os.makedirs(IMAGES, exist_ok=True)
    os.makedirs(QUERIES, exist_ok=True)

    print("Writing sample images:")
    sunset = load_or_make("sunset", args.fresh)
    city = load_or_make("city", args.fresh)
    load_or_make("forest", args.fresh)

    sunset_crop = crop_repost(sunset)
    save(sunset_crop, IMAGES, "sunset_crop.jpg", quality=80)
    save(screenshot(sunset_crop), IMAGES, "sunset_crop_screenshot.jpg", quality=70)
    save(meme(city, "THE CITY NEVER SLEEPS"), IMAGES, "city_meme.jpg", quality=85)

    save(screenshot(sunset).resize((480, 360)), QUERIES, "query_sunset_screenshot.jpg", quality=60)
    save(make_abstract(), QUERIES, "query_unrelated.jpg", quality=90)


if __name__ == "__main__":
    main()
