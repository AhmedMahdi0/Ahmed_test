"""Shadow Duel post and type: bloom, vignette, label cards and the headline.

    python overlay.py raw.png out.jpg "BEAT YESTERDAY."
Reads raw.json (label anchors written by the render script).
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
BEBAS = os.path.join(HERE, 'fonts', 'BebasNeue-Regular.woff')
INTER = os.path.join(HERE, 'fonts', 'Inter-Medium.woff')
BONE, INK, OBS, TEAL = (242, 237, 228), (20, 22, 31), (14, 16, 22), (56, 225, 208)


def bloom(img, threshold=200, radius=18, amount=0.55):
    lum = img.convert('L').point(lambda v: 255 if v > threshold else int(v * v / threshold / 4))
    bright = ImageChops.multiply(img, Image.merge('RGB', [lum] * 3))
    glow = bright.filter(ImageFilter.GaussianBlur(radius))
    glow2 = bright.filter(ImageFilter.GaussianBlur(radius * 3))
    glow = Image.blend(glow, glow2, 0.5).point(lambda v: int(v * amount))
    return ImageChops.add(img, glow)


def vignette(img, strength=0.35):
    w, h = img.size
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).ellipse((-w * 0.25, -h * 0.12, w * 1.25, h * 1.12), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(w * 0.18))
    dark = Image.new('RGB', (w, h), INK)
    return Image.composite(img, Image.blend(img, dark, strength), m)


def label(d, anchor, text, fill, fg, border=None, size=40, lift=70):
    f = ImageFont.truetype(BEBAS, size)
    x0, y0, x1, y1 = f.getbbox(text)
    tw, th = x1 - x0, y1 - y0
    px, py = 16, 8
    cx, cy = anchor[0], anchor[1] - lift
    box = (cx - tw / 2 - px, cy - th - py * 2, cx + tw / 2 + px, cy)
    d.rounded_rectangle(box, radius=6, fill=fill, outline=border, width=3 if border else 0)
    d.polygon([(cx - 10, cy - 1), (cx + 10, cy - 1), (cx, cy + 12)], fill=border or fill)
    if border:
        d.polygon([(cx - 6, cy - 3), (cx + 6, cy - 3), (cx, cy + 5)], fill=fill)
    d.text((cx - tw / 2 - x0, cy - th - py - y0), text, font=f, fill=fg)


def headline(d, w, text, y, size=150):
    f = ImageFont.truetype(BEBAS, size)
    x0, y0, x1, y1 = f.getbbox(text)
    d.text(((w - (x1 - x0)) / 2 - x0, y - y0), text, font=f, fill=BONE)


def main(src, dst, words):
    img = Image.open(src).convert('RGB')
    a = json.load(open(os.path.splitext(src)[0] + '.json'))
    k = img.size[0] / a['size'][0]
    img = vignette(bloom(img))
    d = ImageDraw.Draw(img)
    s = img.size[0] / 1080
    label(d, [v * k for v in a['you']], 'YOU', BONE, INK, size=int(42 * s), lift=int(20 * s))
    label(d, [v * k for v in a['old_you']], 'OLD YOU', OBS, TEAL, border=TEAL, size=int(42 * s), lift=int(20 * s))
    if words:
        headline(d, img.size[0], words, int(img.size[1] * 0.14), int(150 * s))
    img.save(dst, quality=93)
    print('done', dst)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else '')
