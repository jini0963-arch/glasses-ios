"""AI로 만든 단체 사진 + 'Fur Hire' 글자 → 유튜브 배너(2560x1440)와 프로필(800x800).

  python make_banner.py <단체사진> <프로필사진>

유튜브 배너 안전 영역(모든 기기에서 보이는 부분): 가운데 1546x423.
글자와 동물을 이 영역 안에 배치하고, 바깥쪽은 같은 남색으로 자연스럽게 이어 붙인다.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
FONTS = Path.home() / ".fonts"
SERIF = str(FONTS / "DMSerifDisplay-Regular.ttf")
ITALIC = str(FONTS / "DMSerifDisplay-Italic.ttf")
SANS = str(FONTS / "Montserrat%5Bwght%5D.ttf")
W, H = 2560, 1440
SAFE = (507, 508, 2053, 931)  # x0, y0, x1, y1
NAVY = (1, 7, 24)
CREAM, GOLD, GREY = (246, 238, 224), (214, 166, 80), (176, 182, 196)


def soft_mask(size, feather):
    w, h = size
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rectangle([feather, feather, w - feather, h - feather], fill=255)
    return m.filter(ImageFilter.GaussianBlur(feather / 2))


def banner(group_path, out):
    src = Image.open(group_path).convert("RGB")
    # 동물들이 있는 영역만 (원본 1672x941 기준 비율로 자름)
    sw, sh = src.size
    crop = src.crop((int(sw * 0.03), int(sh * 0.19), int(sw * 0.985), int(sh * 0.83)))
    f_title = ImageFont.truetype(SERIF, 160)
    text_w = int(f_title.getlength("Fur Hire")) + 30
    avail_w = (SAFE[2] - SAFE[0]) - text_w - 70  # 글자 옆에 남는 폭
    s = min(avail_w / crop.width, 430 / crop.height)
    crop = crop.resize((int(crop.width * s), int(crop.height * s)), Image.LANCZOS)
    target_h = crop.height
    canvas = Image.new("RGB", (W, H), NAVY)
    # 동물 뒤 은은한 금빛 조명
    glow = Image.new("RGB", (W, H), NAVY)
    gd = ImageDraw.Draw(glow)
    gx = SAFE[2] - crop.width // 2 - 10
    gd.ellipse([gx - 620, 720 - 260, gx + 620, 720 + 260], fill=(40, 30, 20))
    canvas = Image.blend(canvas, glow.filter(ImageFilter.GaussianBlur(160)), 1.0)

    x = SAFE[2] - crop.width + 10
    y = 720 - target_h // 2 + 8
    canvas.paste(crop, (x, y), soft_mask(crop.size, 40))

    d = ImageDraw.Draw(canvas)
    tx = SAFE[0] + 30
    f_tag = ImageFont.truetype(ITALIC, 44)
    f_sub = ImageFont.truetype(SANS, 38)
    f_sub.set_variation_by_name("Bold")
    d.rectangle([tx, 572, tx + 90, 576], fill=GOLD)
    d.text((tx, 592), "A new shift, every day.", font=f_tag, fill=GREY)
    d.text((tx - 6, 648), "Fur Hire", font=f_title, fill=CREAM)
    # 자간 넓힌 부제
    cx = tx
    for ch in "ANIMALS AT WORK":
        d.text((cx, 840), ch, font=f_sub, fill=GOLD)
        cx += f_sub.getlength(ch) + (14 if ch != " " else 18)
    canvas.save(out, quality=95)


def profile(path, out):
    im = Image.open(path).convert("RGB")
    side = min(im.size)
    im = im.crop(((im.width - side) // 2, (im.height - side) // 2,
                  (im.width + side) // 2, (im.height + side) // 2)).resize((800, 800), Image.LANCZOS)
    im.save(out, quality=95)


if __name__ == "__main__":
    banner(sys.argv[1], HERE / "banner_2560x1440.jpg")
    profile(sys.argv[2], HERE / "profile_800.jpg")
    print("done")
