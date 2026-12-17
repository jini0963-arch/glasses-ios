"""채널 브랜딩 이미지 생성: 프로필 로고(800x800), 배너(2560x1440).
필요: pycairo, 글꼴 DM Serif Display + Montserrat (Google Fonts, OFL 라이선스)
"""
import math
from pathlib import Path

import cairo

HERE = Path(__file__).resolve().parent
NAVY, NAVY2 = (0.059, 0.106, 0.176), (0.09, 0.16, 0.26)
CREAM = (0.957, 0.922, 0.867)
GOLD = (0.831, 0.635, 0.298)
SERIF, SANS = "DM Serif Display", "Montserrat"


def ellipse(c, x, y, rx, ry, rot=0.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(rx, ry)
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.restore()


def mark(c, cx, cy, s, paw=CREAM, tie=GOLD):
    """발바닥 + 넥타이 = '일하는 동물' 심볼. s = 크기 배율."""
    # 발가락 4개
    for dx, dy, rx, ry, rot in [(-0.42, -0.30, 0.15, 0.19, -0.35), (-0.15, -0.52, 0.15, 0.20, -0.1),
                                (0.15, -0.52, 0.15, 0.20, 0.1), (0.42, -0.30, 0.15, 0.19, 0.35)]:
        ellipse(c, cx + dx * s, cy + dy * s, rx * s, ry * s, rot)
        c.set_source_rgb(*paw)
        c.fill()
    # 메인 패드 (둥근 삼각형)
    c.save()
    c.translate(cx, cy + 0.08 * s)
    c.scale(s, s)
    c.move_to(0, -0.22)
    c.curve_to(0.22, -0.22, 0.42, 0.02, 0.38, 0.18)
    c.curve_to(0.34, 0.33, 0.16, 0.30, 0, 0.30)
    c.curve_to(-0.16, 0.30, -0.34, 0.33, -0.38, 0.18)
    c.curve_to(-0.42, 0.02, -0.22, -0.22, 0, -0.22)
    c.close_path()
    c.restore()
    c.set_source_rgb(*paw)
    c.fill()
    # 넥타이 (메인 패드 위에 얹음)
    c.save()
    c.translate(cx, cy + 0.08 * s)
    c.scale(s, s)
    c.move_to(-0.07, -0.13)  # 매듭
    c.line_to(0.07, -0.13)
    c.line_to(0.05, -0.04)
    c.line_to(-0.05, -0.04)
    c.close_path()
    c.move_to(-0.05, -0.03)  # 몸통
    c.line_to(0.05, -0.03)
    c.line_to(0.09, 0.20)
    c.line_to(0.0, 0.29)
    c.line_to(-0.09, 0.20)
    c.close_path()
    c.restore()
    c.set_source_rgb(*tie)
    c.fill()


def text(c, s, x, y, font, size, color, weight=cairo.FONT_WEIGHT_NORMAL, spacing=0.0, align="center",
         slant=cairo.FONT_SLANT_NORMAL):
    c.select_font_face(font, slant, weight)
    c.set_font_size(size)
    widths = [c.text_extents(ch).x_advance for ch in s]
    total = sum(widths) + spacing * (len(s) - 1)
    x0 = x - total / 2 if align == "center" else x
    c.set_source_rgb(*color)
    for ch, w in zip(s, widths):
        c.move_to(x0, y)
        c.show_text(ch)
        x0 += w + spacing
    return total


def logo(path):
    S = 800
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    c = cairo.Context(surf)
    g = cairo.RadialGradient(S * 0.4, S * 0.35, 50, S / 2, S / 2, S * 0.75)
    g.add_color_stop_rgb(0, *NAVY2)
    g.add_color_stop_rgb(1, *NAVY)
    c.rectangle(0, 0, S, S)
    c.set_source(g)
    c.fill()
    c.arc(S / 2, S / 2, S * 0.40, 0, 2 * math.pi)  # 유튜브 원형 크롭 안쪽 금색 링
    c.set_source_rgb(*GOLD)
    c.set_line_width(10)
    c.stroke()
    mark(c, S / 2, S / 2 + 18, 360)
    surf.write_to_png(str(path))


def banner(path):
    Wd, Ht = 2560, 1440
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, Wd, Ht)
    c = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, Wd, Ht)
    g.add_color_stop_rgb(0, *NAVY)
    g.add_color_stop_rgb(0.5, *NAVY2)
    g.add_color_stop_rgb(1, *NAVY)
    c.rectangle(0, 0, Wd, Ht)
    c.set_source(g)
    c.fill()
    # 은은한 발자국 패턴 (TV·데스크톱 바깥 영역)
    for i in range(70):
        x = (i * 397) % Wd
        y = (i * 233) % Ht
        if abs(x - Wd / 2) < 820 and abs(y - Ht / 2) < 260:
            continue
        c.save()
        c.translate(x, y)
        c.rotate((i % 7) * 0.45)
        mark(c, 0, 0, 70, paw=(0.16, 0.24, 0.36), tie=(0.16, 0.24, 0.36))
        c.restore()
    # 중앙 안전 영역 1546x423
    cy = Ht / 2
    mark(c, Wd / 2 - 560, cy + 8, 250)
    c.arc(Wd / 2 - 560, cy + 8, 165, 0, 2 * math.pi)
    c.set_source_rgb(*GOLD)
    c.set_line_width(6)
    c.stroke()
    text(c, "Fur Hire", Wd / 2 - 400, cy + 40, SERIF, 210, CREAM, align="left")
    text(c, "ANIMALS  AT  WORK", Wd / 2 - 392, cy + 125, SANS, 46, GOLD, cairo.FONT_WEIGHT_BOLD, 9,
         align="left")
    c.rectangle(Wd / 2 - 392, cy - 168, 120, 5)
    c.set_source_rgb(*GOLD)
    c.fill()
    text(c, "A new shift, every day.", Wd / 2 - 395, cy - 120, SERIF, 52, (0.78, 0.76, 0.72),
         align="left", slant=cairo.FONT_SLANT_ITALIC)
    surf.write_to_png(str(path))


if __name__ == "__main__":
    logo(HERE / "profile_800.png")
    banner(HERE / "banner_2560x1440.png")
    print("done")
