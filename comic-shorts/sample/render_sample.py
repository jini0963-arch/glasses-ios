"""무료 샘플: 코드만으로 만드는 2D 코믹 쇼츠 '뭉치의 새벽 콘서트' (20초, 9:16).

그림·움직임(pycairo), 노래·효과음(numpy 합성), 인코딩(ffmpeg) 모두 무료.
  pip install pycairo numpy
  python sample/render_sample.py  →  sample/munchi_concert.mp4
"""
from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import cairo
import numpy as np

W, H, FPS, DUR = 720, 1280, 30, 20.0
SR = 44100
HERE = Path(__file__).resolve().parent
FONT = "Noto Sans CJK KR"
rng = np.random.default_rng(7)


# ------------------------------------------------------------------ helpers
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, a, b):
    return clamp((t - a) / (b - a))


def ease(x):
    return x * x * (3 - 2 * x)


def back_out(x):
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def hexc(h, a=1.0):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def fill(ctx, color, a=None):
    c = hexc(color) if isinstance(color, str) else color
    if a is not None:
        c = c[:3] + (a,)
    ctx.set_source_rgba(*c)
    ctx.fill()


def ellipse(ctx, x, y, rx, ry):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def outline(ctx, w=5, color="#2a1d17"):
    ctx.set_source_rgba(*hexc(color))
    ctx.set_line_width(w)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()


def text(ctx, s, x, y, size, color="#ffffff", stroke=10, scolor="#000000", align="center",
         bold=True, alpha=1.0):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ext = ctx.text_extents(s)
    tx = x - ext.x_advance / 2 if align == "center" else x
    ctx.move_to(tx, y)
    ctx.text_path(s)
    if stroke:
        ctx.set_source_rgba(*hexc(scolor)[:3], alpha)
        ctx.set_line_width(stroke)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
    ctx.set_source_rgba(*hexc(color)[:3], alpha)
    ctx.fill()
    return tx, ext.x_advance


# ------------------------------------------------------------------ timeline
# (start, dur, midi, syllable, line)
SONG = [
    (3.25, .25, 69, "생", 0), (3.5, .5, 72, "선~", 0), (4.0, .25, 71, "없", 0), (4.25, .5, 69, "인~", 0),
    (4.75, .25, 64, "못", 0), (5.0, .25, 67, "살", 0), (5.25, .6, 69, "아~", 0),
    (6.0, .25, 72, "새", 1), (6.25, .25, 74, "벽", 1), (6.5, .25, 76, "에", 1), (6.75, .5, 74, "도~", 1),
    (7.25, .25, 72, "배", 1), (7.5, .25, 71, "고", 1), (7.75, .7, 69, "파~", 1),
    (8.5, .5, 76, "냐", 2), (9.0, .25, 77, "아", 2), (9.25, .25, 76, "아~", 2), (9.5, .25, 74, "냐", 2),
    (9.75, .55, 72, "옹~", 2),
]
CLIMAX = (10.5, 13.5)
SCRATCH = 13.5
STUFF = 14.2


def singing_amount(t):
    """뭉치 입 벌림 0..1"""
    for s, d, _, _, _ in SONG:
        if s <= t < s + d:
            x = (t - s) / d
            return 0.55 + 0.45 * math.sin(math.pi * min(1, x * 1.4)) * (0.8 + 0.2 * math.sin(t * 40))
    if CLIMAX[0] <= t < CLIMAX[1]:
        return clamp(0.6 + 0.6 * prog(t, *CLIMAX)) + 0.05 * math.sin(t * 60)
    return 0.0


# ------------------------------------------------------------------ background
def draw_kitchen(ctx, t, crack):
    g = cairo.LinearGradient(0, 0, 0, 930)
    g.add_color_stop_rgb(0, *hexc("#5b3f31")[:3])
    g.add_color_stop_rgb(1, *hexc("#c98f5e")[:3])
    ctx.rectangle(0, 0, W, 930)
    ctx.set_source(g)
    ctx.fill()
    # 벽 타일 줄
    ctx.set_source_rgba(1, 1, 1, 0.05)
    for y in range(560, 930, 46):
        ctx.rectangle(0, y, W, 2)
    ctx.fill()
    # 창문 + 달
    wx, wy, ww, wh = 400, 290, 260, 230
    rrect(ctx, wx - 12, wy - 12, ww + 24, wh + 24, 10)
    fill(ctx, "#3b2a22")
    sky = cairo.LinearGradient(0, wy, 0, wy + wh)
    sky.add_color_stop_rgb(0, *hexc("#141b3d")[:3])
    sky.add_color_stop_rgb(1, *hexc("#33407a")[:3])
    ctx.rectangle(wx, wy, ww, wh)
    ctx.set_source(sky)
    ctx.fill()
    ctx.arc(wx + 190, wy + 70, 34, 0, 2 * math.pi)
    fill(ctx, "#fff3c4")
    ctx.arc(wx + 205, wy + 60, 30, 0, 2 * math.pi)
    fill(ctx, "#1a2248")
    for i, (sx, sy) in enumerate([(40, 40), (90, 120), (140, 30), (60, 180), (220, 170), (120, 90)]):
        a = 0.5 + 0.5 * math.sin(t * 3 + i)
        ctx.arc(wx + sx, wy + sy, 2.5, 0, 2 * math.pi)
        fill(ctx, (1, 1, 1, a))
    ctx.rectangle(wx + ww / 2 - 4, wy, 8, wh)
    ctx.rectangle(wx, wy + wh / 2 - 4, ww, 8)
    fill(ctx, "#3b2a22")
    if crack > 0:  # 고음에 금 가는 창문
        ctx.set_source_rgba(1, 1, 1, 0.9)
        ctx.set_line_width(3)
        cx, cy = wx + 70, wy + 150
        for ang in [0.2, 1.3, 2.4, 3.6, 4.6, 5.6]:
            ctx.move_to(cx, cy)
            r = 0
            for k in range(4):
                r += 28 * crack
                ctx.line_to(cx + r * math.cos(ang + 0.25 * (-1) ** k), cy + r * math.sin(ang + 0.25 * (-1) ** k))
        ctx.stroke()
    # 위쪽 찬장
    ctx.rectangle(0, 0, W, 250)
    fill(ctx, "#2c4a3b")
    for x in range(0, W, 180):
        rrect(ctx, x + 12, 14, 156, 220, 8)
        outline(ctx, 4, "#1f3529")
        rrect(ctx, x + 150, 110, 8, 50, 4)
        fill(ctx, "#d9b45a")
    # 조명
    for lx in (180, 540):
        ctx.move_to(lx, 250)
        ctx.line_to(lx, 270)
        outline(ctx, 3, "#222")
        glow = cairo.RadialGradient(lx, 285, 5, lx, 285, 160)
        glow.add_color_stop_rgba(0, 1, 0.9, 0.6, 0.55)
        glow.add_color_stop_rgba(1, 1, 0.9, 0.6, 0)
        ctx.arc(lx, 285, 160, 0, 2 * math.pi)
        ctx.set_source(glow)
        ctx.fill()
        ellipse(ctx, lx, 280, 30, 14)
        fill(ctx, "#ffe9b0")
    # 레인지 후드
    ctx.move_to(470, 560)
    ctx.line_to(670, 560)
    ctx.line_to(640, 610)
    ctx.line_to(500, 610)
    ctx.close_path()
    fill(ctx, "#8d8f93")


def draw_counter(ctx, t, pan_shake, steam_on):
    # 상판
    ctx.rectangle(0, 925, W, 40)
    fill(ctx, "#25252b")
    ctx.rectangle(0, 925, W, 6)
    fill(ctx, "#4a4a55")
    ctx.rectangle(0, 965, W, H - 965)
    fill(ctx, "#2c4a3b")
    for x in range(0, W, 180):
        rrect(ctx, x + 12, 985, 156, 300, 8)
        outline(ctx, 4, "#1f3529")
        rrect(ctx, x + 70, 1000, 40, 8, 4)
        fill(ctx, "#d9b45a")
    # 화구 + 프라이팬
    ellipse(ctx, 540, 930, 95, 14)
    fill(ctx, "#111")
    for i in range(10):
        a = i / 10 * 2 * math.pi
        ctx.arc(540 + 70 * math.cos(a), 930 + 10 * math.sin(a), 4, 0, 2 * math.pi)
        fill(ctx, "#3d7bff", 0.7 + 0.3 * math.sin(t * 20 + i))
    dx = pan_shake * math.sin(t * 70) * 6
    ctx.move_to(610 + dx, 905)
    ctx.line_to(700 + dx, 890)
    outline(ctx, 12, "#1b1b1b")
    ellipse(ctx, 540 + dx, 908, 80, 22)
    fill(ctx, "#1d1d1f")
    ellipse(ctx, 540 + dx, 904, 68, 16)
    fill(ctx, "#333")
    # 계란 프라이
    ellipse(ctx, 525 + dx, 903, 30, 10)
    fill(ctx, "#fff8ec")
    ellipse(ctx, 525 + dx, 901, 10, 6)
    fill(ctx, "#ffb81c")
    if steam_on:
        for i in range(6):
            ph = (t * 0.6 + i / 6) % 1
            x = 520 + 30 * math.sin(i * 2.1 + t * 2) + i * 8
            y = 890 - ph * 180
            ctx.arc(x, y, 10 + 18 * ph, 0, 2 * math.pi)
            fill(ctx, (1, 1, 1, 0.25 * (1 - ph)))


# ------------------------------------------------------------------ 콩이 (삼색 아기 고양이)
def draw_kongi(ctx, t, x, look, hat_off, arm_target=None, hold_fish=False):
    hy = 700 + 4 * math.sin(t * 2.2)
    ctx.save()
    ctx.translate(x, 0)
    # 몸 + 앞치마
    ellipse(ctx, 0, 850, 70, 95)
    fill(ctx, "#f7f3ee")
    ctx.move_to(-55, 790)
    ctx.line_to(55, 790)
    ctx.line_to(62, 930)
    ctx.line_to(-62, 930)
    ctx.close_path()
    fill(ctx, "#8fd3b8")
    ctx.move_to(-30, 790)
    ctx.curve_to(-20, 760, 20, 760, 30, 790)
    outline(ctx, 5, "#6fb89c")
    # 팔: 프라이팬 젓기 or 뭉치에게 생선 넣기
    if arm_target is None:
        ang = math.sin(t * 6) * 0.25
        hx, hy2 = -60 + 20 * math.sin(t * 6), 880
        ctx.move_to(-30, 820)
        ctx.line_to(hx, hy2)
        outline(ctx, 26, "#f7f3ee")
        ctx.move_to(hx, hy2)
        ctx.line_to(hx - 50 * math.cos(ang), hy2 + 30)
        outline(ctx, 7, "#9a6b3f")
    else:
        ax, ay = arm_target[0] - x, arm_target[1]
        ctx.move_to(-30, 820)
        ctx.line_to(ax + 20, ay)
        outline(ctx, 26, "#f7f3ee")
        ctx.arc(ax + 20, ay, 15, 0, 2 * math.pi)
        fill(ctx, "#f7f3ee")
        if hold_fish:
            draw_fish(ctx, ax - 20, ay, 1.0)
    # 머리
    turn = look  # 0=프라이팬 쪽, 1=카메라
    fx = (1 - turn) * -14
    for sx in (-1, 1):
        ctx.move_to(fx + sx * 62, hy - 30)
        ctx.line_to(fx + sx * 48, hy - 92)
        ctx.line_to(fx + sx * 18, hy - 60)
        ctx.close_path()
        fill(ctx, "#e58a3a" if sx < 0 else "#2b2b2b")
    ctx.save()
    ctx.arc(fx, hy, 72, 0, 2 * math.pi)
    ctx.clip()
    ctx.paint_with_alpha(0)
    ctx.rectangle(-200, 0, 400, 2000)
    fill(ctx, "#f7f3ee")
    ellipse(ctx, fx - 50, hy - 40, 55, 45)
    fill(ctx, "#e58a3a")
    ellipse(ctx, fx + 55, hy - 35, 40, 50)
    fill(ctx, "#2b2b2b")
    ctx.restore()
    ctx.arc(fx, hy, 72, 0, 2 * math.pi)
    outline(ctx, 4)
    # 무표정 눈 (반쯤 감김)
    ex = fx + (1 - turn) * -10
    for sx in (-1, 1):
        cx = ex + sx * 28
        ctx.arc(cx, hy + 2, 13, 0, 2 * math.pi)
        fill(ctx, "#6bb36b")
        ctx.arc(cx + (1 - turn) * -3, hy + 4, 6, 0, 2 * math.pi)
        fill(ctx, "#111")
        ctx.rectangle(cx - 16, hy - 16, 32, 16)
        fill(ctx, "#f7f3ee" if sx > 0 or True else "#f7f3ee")
        ctx.move_to(cx - 15, hy)
        ctx.line_to(cx + 15, hy)
        outline(ctx, 4)
    # 코, 입
    ctx.move_to(ex - 5, hy + 22)
    ctx.line_to(ex + 5, hy + 22)
    ctx.line_to(ex, hy + 28)
    ctx.close_path()
    fill(ctx, "#f28da0")
    ctx.move_to(ex - 10, hy + 40)
    ctx.line_to(ex + 10, hy + 40)
    outline(ctx, 3)
    for sx in (-1, 1):
        for k in (-1, 0, 1):
            ctx.move_to(ex + sx * 30, hy + 30 + k * 7)
            ctx.line_to(ex + sx * 75, hy + 26 + k * 12)
    outline(ctx, 2, "#7a6a60")
    # 요리사 모자
    if hat_off < 1:
        hx_ = fx + hat_off * 260
        hy_ = hy - 75 - hat_off * 420
        ctx.save()
        ctx.translate(hx_, hy_)
        ctx.rotate(hat_off * 4)
        rrect(ctx, -45, -10, 90, 30, 8)
        fill(ctx, "#ffffff")
        for cx, cy, r in [(-30, -35, 30), (0, -55, 36), (30, -35, 30)]:
            ctx.arc(cx, cy, r, 0, 2 * math.pi)
            fill(ctx, "#ffffff")
        rrect(ctx, -45, -10, 90, 30, 8)
        outline(ctx, 3, "#c8c8c8")
        ctx.restore()
    ctx.restore()


def draw_fish(ctx, x, y, s):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ellipse(ctx, 0, 0, 48, 20)
    fill(ctx, "#d98b2b")
    ctx.move_to(40, 0)
    ctx.line_to(70, -20)
    ctx.line_to(70, 20)
    ctx.close_path()
    fill(ctx, "#c47a20")
    for k in range(3):
        ctx.move_to(-10 + k * 14, -14)
        ctx.line_to(-16 + k * 14, 14)
    outline(ctx, 3, "#a85f14")
    ctx.arc(-30, -4, 4, 0, 2 * math.pi)
    fill(ctx, "#111")
    ctx.restore()


# ------------------------------------------------------------------ 뭉치 (회색 고양이, 노란 우비)
def draw_munchi(ctx, t, mouth, eyes, tilt, cheeks, fish_in_mouth, chew):
    nx, ny = 250, 760  # 목 기준점
    breathe = 4 * math.sin(t * 2)
    # 몸통 우비
    ctx.move_to(70, H + 10)
    ctx.curve_to(60, 900, 110, 760 + breathe, 250, 745 + breathe)
    ctx.curve_to(390, 760 + breathe, 450, 900, 440, H + 10)
    ctx.close_path()
    fill(ctx, "#f5c518")
    ctx.move_to(250, 760 + breathe)
    ctx.line_to(250, H)
    outline(ctx, 4, "#c99a00")
    for by in (850, 950, 1050):
        ctx.arc(275, by, 10, 0, 2 * math.pi)
        fill(ctx, "#2c4a3b")
    # 생선 패치
    ctx.save()
    ctx.translate(165, 930)
    ctx.scale(0.7, 0.7)
    rrect(ctx, -60, -35, 120, 70, 18)
    fill(ctx, "#4a90d9")
    ctx.restore()
    draw_fish(ctx, 160, 930, 0.55)
    # 머리 (기울기)
    ctx.save()
    ctx.translate(nx, ny)
    ctx.rotate(tilt)
    ctx.translate(-nx, -ny)
    hx, hy = 250, 600 + breathe
    # 모자(후드)
    ellipse(ctx, hx, hy + 20, 175, 165)
    fill(ctx, "#e8b80f")
    for sx in (-1, 1):  # 귀
        ctx.move_to(hx + sx * 135, hy - 40)
        ctx.line_to(hx + sx * 120, hy - 175)
        ctx.line_to(hx + sx * 40, hy - 125)
        ctx.close_path()
        fill(ctx, "#8e949c")
        ctx.move_to(hx + sx * 118, hy - 70)
        ctx.line_to(hx + sx * 112, hy - 145)
        ctx.line_to(hx + sx * 65, hy - 115)
        ctx.close_path()
        fill(ctx, "#f2a7b5")
    ellipse(ctx, hx, hy, 160 + cheeks * 12, 148)
    fill(ctx, "#8e949c")
    ellipse(ctx, hx, hy, 160 + cheeks * 12, 148)
    outline(ctx, 5)
    # 이마 줄무늬
    for k in (-1, 0, 1):
        ctx.move_to(hx + k * 26, hy - 140)
        ctx.line_to(hx + k * 20, hy - 100)
    outline(ctx, 8, "#6f757d")
    # 볼(주둥이)
    for sx in (-1, 1):
        ellipse(ctx, hx + sx * (38 + cheeks * 22), hy + 55, 52 + cheeks * 26, 40 + cheeks * 18)
        fill(ctx, "#b9bec4")
    if cheeks > 0:
        for sx in (-1, 1):
            ellipse(ctx, hx + sx * 95, hy + 40, 22, 12)
            fill(ctx, "#f28da0", 0.6)
    # 눈
    if eyes == "closed":
        for sx in (-1, 1):
            ctx.arc(hx + sx * 62, hy - 5, 26, math.pi * 1.1, math.pi * 1.9)
            outline(ctx, 7)
        for sx in (-1, 1):  # 진지한 눈썹
            ctx.move_to(hx + sx * 95, hy - 70)
            ctx.line_to(hx + sx * 35, hy - 52)
            outline(ctx, 7)
    elif eyes == "happy":
        for sx in (-1, 1):
            ctx.arc(hx + sx * 62, hy + 5, 24, math.pi * 1.15, math.pi * 1.85)
            outline(ctx, 7)
    else:
        big = 1.35 if eyes == "wide" else 1.0
        for sx in (-1, 1):
            ctx.arc(hx + sx * 62, hy - 5, 32 * big, 0, 2 * math.pi)
            fill(ctx, "#ffffff" if eyes == "wide" else "#d9822b")
            ctx.arc(hx + sx * 62, hy - 5, 32 * big, 0, 2 * math.pi)
            outline(ctx, 4)
            ctx.arc(hx + sx * 62, hy - 2, (8 if eyes == "wide" else 17), 0, 2 * math.pi)
            fill(ctx, "#111")
            ctx.arc(hx + sx * 62 + 8, hy - 14, 6, 0, 2 * math.pi)
            fill(ctx, "#ffffff")
    # 코
    ctx.move_to(hx - 14, hy + 25)
    ctx.line_to(hx + 14, hy + 25)
    ctx.line_to(hx, hy + 40)
    ctx.close_path()
    fill(ctx, "#e57f95")
    # 입
    my = hy + 52
    if mouth > 0.02:
        mw, mh = 30 + 45 * mouth, 18 + 95 * mouth
        ellipse(ctx, hx, my + mh / 2, mw, mh / 2 + 4)
        fill(ctx, "#5a1a22")
        ctx.save()
        ellipse(ctx, hx, my + mh / 2, mw, mh / 2 + 4)
        ctx.clip()
        ellipse(ctx, hx, my + mh, mw * 0.8, mh * 0.35)
        fill(ctx, "#f07c8c")
        ctx.restore()
        for sx in (-1, 1):  # 송곳니
            ctx.move_to(hx + sx * mw * 0.55, my + 4)
            ctx.line_to(hx + sx * mw * 0.45, my + 20)
            ctx.line_to(hx + sx * mw * 0.35, my + 6)
            ctx.close_path()
            fill(ctx, "#ffffff")
        ellipse(ctx, hx, my + mh / 2, mw, mh / 2 + 4)
        outline(ctx, 5)
    else:
        cy = my + chew * 6
        ctx.move_to(hx - 30, cy)
        ctx.curve_to(hx - 15, cy + 14, hx, cy + 10, hx, cy)
        ctx.curve_to(hx, cy + 10, hx + 15, cy + 14, hx + 30, cy)
        outline(ctx, 5)
    if fish_in_mouth:  # 입에서 삐져나온 생선 꼬리
        ctx.save()
        ctx.translate(hx + 30, my + 6 + chew * 6)
        ctx.rotate(-0.35 + 0.15 * math.sin(t * 14))
        ctx.rectangle(0, -9, 45, 18)
        fill(ctx, "#d98b2b")
        ctx.move_to(40, 0)
        ctx.line_to(78, -26)
        ctx.line_to(78, 26)
        ctx.close_path()
        fill(ctx, "#c47a20")
        ctx.restore()
    # 수염
    for sx in (-1, 1):
        for k in (-1, 0, 1):
            ctx.move_to(hx + sx * (80 + cheeks * 25), hy + 50 + k * 12)
            ctx.line_to(hx + sx * (180 + cheeks * 20), hy + 40 + k * 22)
    outline(ctx, 3, "#eeeeee")
    ctx.restore()
    # 국자 마이크 + 앞발
    if not fish_in_mouth:
        px, py = 400, 840 + 8 * math.sin(t * 4) * (mouth > 0)
        ctx.move_to(px, py)
        ctx.line_to(335, 705)
        outline(ctx, 10, "#c0c4cc")
        ellipse(ctx, 322, 688, 34, 26)
        fill(ctx, "#d7dbe2")
        ellipse(ctx, 322, 688, 34, 26)
        outline(ctx, 4, "#7d828a")
        ctx.arc(px, py, 34, 0, 2 * math.pi)
        fill(ctx, "#8e949c")
        ctx.arc(px, py, 34, 0, 2 * math.pi)
        outline(ctx, 4)
    else:  # 배 두드리며 만족
        for sx in (-1, 1):
            py = 900 + 6 * math.sin(t * 8 + sx)
            ctx.arc(250 + sx * 60, py, 34, 0, 2 * math.pi)
            fill(ctx, "#8e949c")
            ctx.arc(250 + sx * 60, py, 34, 0, 2 * math.pi)
            outline(ctx, 4)
            for k in (-1, 0, 1):
                ctx.move_to(250 + sx * 60 + k * 11, py - 30)
                ctx.line_to(250 + sx * 60 + k * 11, py - 16)
            outline(ctx, 3)


# ------------------------------------------------------------------ 효과
def spotlight(ctx, t, amt):
    if amt <= 0:
        return
    g = cairo.RadialGradient(250, 640, 180, 250, 640, 760)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0.05, 0.6 * amt)
    ctx.rectangle(-200, -200, W + 400, H + 400)
    ctx.set_source(g)
    ctx.fill()
    for i, col in enumerate([(1, 0.3, 0.7), (0.3, 0.7, 1)]):
        a = math.sin(t * 1.5 + i * 2) * 0.5
        ctx.save()
        ctx.translate(120 + 480 * i, -50)
        ctx.rotate(a + (0.3 if i == 0 else -0.3))
        ctx.move_to(-20, 0)
        ctx.line_to(20, 0)
        ctx.line_to(220, 1100)
        ctx.line_to(-220, 1100)
        ctx.close_path()
        ctx.set_source_rgba(*col, 0.13 * amt)
        ctx.fill()
        ctx.restore()


def notes(ctx, t, amt):
    if amt <= 0:
        return
    for i in range(7):
        ph = (t * 0.45 + i / 7) % 1
        x = 330 + 60 * i * 0.6 + 40 * math.sin(t * 3 + i)
        y = 640 - ph * 420
        text(ctx, "♪" if i % 2 else "♫", x, y, 52, "#ffe066", 6, "#5b3f31", alpha=amt * (1 - ph))


def rings(ctx, t, amt):
    for i in range(3):
        ph = (t * 2.2 + i / 3) % 1
        ctx.arc(255, 700, 80 + ph * 520, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, 0.45 * (1 - ph) * amt)
        ctx.set_line_width(10 * (1 - ph) + 2)
        ctx.stroke()


def speech_bubble(ctx, s, x, y, appear):
    if appear <= 0:
        return
    sc = max(0.02, back_out(appear))
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(sc, sc)
    rrect(ctx, -150, -60, 300, 90, 30)
    ctx.move_to(-10, 28)
    ctx.line_to(20, 70)
    ctx.line_to(30, 28)
    fill(ctx, "#ffffff")
    rrect(ctx, -150, -60, 300, 90, 30)
    outline(ctx, 4, "#222")
    text(ctx, s, 0, 0, 40, "#222222", 0)
    ctx.restore()


def karaoke(ctx, t):
    lines = {}
    for s, d, _, syl, ln in SONG:
        lines.setdefault(ln, []).append((s, d, syl))
    cur = None
    for ln, syls in lines.items():
        if syls[0][0] - 0.3 <= t < syls[-1][0] + syls[-1][1] + 0.15:
            cur = syls
    if cur is None:
        return
    rrect(ctx, 60, 905, 600, 110, 30)
    fill(ctx, (0, 0, 0, 0.55))
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(62)
    widths = [ctx.text_extents(s).x_advance for _, _, s in cur]
    gap = 10
    total = sum(widths) + gap * (len(cur) - 1)
    x = W / 2 - total / 2
    for (s, d, syl), w in zip(cur, widths):
        text(ctx, syl, x, 983, 62, "#ffffff", 8, "#000000", align="left")
        p = prog(t, s, s + d)
        if p > 0:
            ctx.save()
            ctx.rectangle(x - 5, 900, (w + 10) * p, 120)
            ctx.clip()
            text(ctx, syl, x, 983, 62, "#ffd43b", 8, "#d6336c", align="left")
            ctx.restore()
        x += w + gap


def caption(ctx, s, y, t, a, b, size=64, color="#ffffff", shake=0.0):
    if not (a <= t < b):
        return
    p = prog(t, a, a + 0.25)
    out = 1 - prog(t, b - 0.2, b)
    sx = shake * math.sin(t * 90) * 6
    ctx.save()
    ctx.translate(W / 2 + sx, y)
    sc = max(0.02, back_out(p))
    ctx.scale(sc, sc)
    text(ctx, s, 0, 0, size, color, 12, "#000000", alpha=out)
    ctx.restore()


# ------------------------------------------------------------------ 프레임
def camera(t):
    if t < 3:
        return 1.0, 360, 640, 0
    if t < CLIMAX[0]:
        p = ease(prog(t, 3, CLIMAX[0]))
        return 1 + 0.08 * p, 360 - 40 * p, 640, 0
    if t < SCRATCH:
        p = ease(prog(t, CLIMAX[0], CLIMAX[0] + 1.5))
        return 1.08 + 0.3 * p, 320 - 40 * p, 640 - 20 * p, 4 + 10 * prog(t, *CLIMAX)
    if t < 14.9:
        return 1.0, 360, 640, 0
    if t < 15.5:  # 생선 물고 클로즈업
        return 1.35, 290, 640, 0
    return 1.0, 360, 640, 0


def frame(ctx, t):
    ctx.set_source_rgb(0, 0, 0)
    ctx.paint()
    s, fx, fy, shake = camera(t)
    ctx.save()
    ctx.translate(W / 2 + shake * math.sin(t * 83), H / 2 + shake * math.cos(t * 71))
    ctx.scale(s, s)
    ctx.translate(-fx, -fy)

    crack = prog(t, 12.6, 12.75)
    draw_kitchen(ctx, t, crack)

    # 콩이 동작
    look = 0.0
    if 6.6 <= t < 8.3:
        look = ease(prog(t, 6.6, 6.9)) * (1 - ease(prog(t, 8.0, 8.3))) * 0.7
    if t >= 16.4:
        look = ease(prog(t, 16.4, 16.7))
    hat_off = ease(prog(t, 12.0, 12.8))
    kx = 575
    arm = None
    hold = False
    if 13.6 <= t < 15.1:
        go = ease(prog(t, 13.6, 13.95))
        back = ease(prog(t, 14.7, 15.1))
        kx = 575 - 145 * go + 145 * back
        reach = ease(prog(t, 13.95, STUFF))
        arm = (kx - 70 - (kx - 70 - 300) * reach, 860 - 155 * reach)
        hold = t < STUFF
        if t >= 14.6:
            arm = None
    draw_kongi(ctx, t, kx, look, hat_off, arm, hold)

    stuffed = t >= STUFF
    pan_shake = 1.0 if CLIMAX[0] + 0.8 <= t < SCRATCH else 0.0
    draw_counter(ctx, t, pan_shake, not (SCRATCH <= t < 15.0))

    mouth = 0 if stuffed else singing_amount(t)
    if t < 3:
        eyes = "open"
    elif t < SCRATCH:
        eyes = "closed"
    elif t < 15.3:
        eyes = "wide"
    else:
        eyes = "happy"
    tilt = 0.0
    if 3 <= t < CLIMAX[0]:
        tilt = 0.08 * math.sin(t * math.pi)
    elif CLIMAX[0] <= t < SCRATCH:
        tilt = -0.18 * ease(prog(t, CLIMAX[0], CLIMAX[0] + 0.6)) + 0.03 * math.sin(t * 50)
    cheeks = ease(prog(t, STUFF, STUFF + 0.15)) if stuffed else 0
    chew = (0.5 + 0.5 * math.sin(t * 16)) if t >= 15.0 else 0
    draw_munchi(ctx, t, mouth, eyes, tilt, cheeks, stuffed, chew)
    if arm is not None:  # 콩이 팔이 뭉치 앞으로 쑥 들어옴
        ax, ay = arm[0] + 30, arm[1] - 40
        ctx.move_to(kx - 40, 830)
        ctx.line_to(ax, ay)
        outline(ctx, 34, "#2a1d17")
        ctx.move_to(kx - 40, 830)
        ctx.line_to(ax, ay)
        outline(ctx, 26, "#f7f3ee")
        if hold:
            draw_fish(ctx, ax - 45, ay, 1.0)
        ctx.arc(ax, ay, 17, 0, 2 * math.pi)
        fill(ctx, "#f7f3ee")
        ctx.arc(ax, ay, 17, 0, 2 * math.pi)
        outline(ctx, 4)

    spot = prog(t, 3.0, 3.3) * (1 - prog(t, SCRATCH, SCRATCH + 0.05))
    spotlight(ctx, t, spot)
    notes(ctx, t, spot * (0 if t >= CLIMAX[0] else 1))
    if CLIMAX[0] + 0.3 <= t < SCRATCH:
        rings(ctx, t, prog(t, CLIMAX[0] + 0.3, CLIMAX[0] + 0.8))
    if t >= 15.0:  # 하트
        for i in range(4):
            ph = (t * 0.7 + i / 4) % 1
            text(ctx, "♥", 120 + i * 90, 430 - ph * 200, 44, "#ff6b8a", 5, "#ffffff", alpha=1 - ph)
    if 16.6 <= t:
        speech_bubble(ctx, "매일 이래요.", 560, 560, prog(t, 16.6, 16.9))
    ctx.restore()

    # 화면 고정 자막
    caption(ctx, "새벽 2시,", 190, t, 0.3, 3.0, 60)
    caption(ctx, "뭉치의 단독 콘서트", 270, t, 0.8, 3.0, 70, "#ffd43b")
    karaoke(ctx, t)
    caption(ctx, "(못 들은 척)", 330, t, 6.7, 8.3, 46, "#bff5d8")
    caption(ctx, "최고음 도전 중…", 220, t, CLIMAX[0] + 0.2, SCRATCH, 66, "#ff8787", shake=1)
    caption(ctx, "냐아아아아아~!!", 960, t, CLIMAX[0] + 0.2, SCRATCH, 74, "#ffd43b", shake=1.5)
    caption(ctx, "쏙!", 470, t, STUFF, STUFF + 0.8, 120, "#ffffff")
    caption(ctx, "…공연 끝.", 220, t, 15.4, 18.6, 68)
    caption(ctx, "내일 공연도 보러 올 거죠?", 1000, t, 18.2, 20.1, 52, "#ffd43b")
    if t < 0.25:  # 페이드 인
        ctx.set_source_rgba(0, 0, 0, 1 - t / 0.25)
        ctx.paint()


# ------------------------------------------------------------------ 오디오
def mtof(m):
    return 440 * 2 ** ((m - 69) / 12)


def tone_env(n, a=0.01, r=0.05):
    e = np.ones(n)
    na, nr = int(a * SR), int(r * SR)
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def voice(f0, amp, vowel="a"):
    """f0, amp: 샘플별 배열. 포먼트 가산 합성으로 '냐~' 소리."""
    form = {"a": [(800, 90, 1.0), (1250, 110, 0.6), (2600, 160, 0.25)],
            "o": [(500, 80, 1.0), (850, 100, 0.6), (2500, 160, 0.15)]}[vowel]
    phase = np.cumsum(2 * np.pi * f0 / SR)
    out = np.zeros_like(f0)
    for k in range(1, 28):
        fk = k * f0
        w = sum(g * np.exp(-((fk - F) ** 2) / (2 * bw ** 2)) for F, bw, g in form) + 0.02 / k
        w = np.where(fk < SR / 2 - 500, w, 0)
        out += w * np.sin(k * phase)
    return out * amp


def place(buf, sig, t0):
    i = int(t0 * SR)
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i]


def synth_audio(path: Path):
    n = int(DUR * SR)
    mix = np.zeros(n)
    tt = np.arange(n) / SR

    # 지글지글 프라이팬 (항상, 정적 구간 제외)
    noise = rng.standard_normal(n)
    sizzle = np.diff(noise, prepend=0) * 0.012 * (0.7 + 0.3 * np.abs(np.sin(tt * 13)))
    sizzle[(tt >= SCRATCH) & (tt < 15.0)] = 0
    mix += sizzle

    # 마이크 톡톡
    for tk in (1.7, 2.1):
        m = int(0.08 * SR)
        x = np.arange(m) / SR
        place(mix, np.sin(2 * np.pi * 90 * x) * np.exp(-x * 60) * 0.5, tk)

    # 트로트 반주 (쿵짝) 3.0 ~ 13.5
    beat = 0.5
    chords = [57, 50, 52, 57]  # A, D, E, A 베이스
    b = 3.0
    i = 0
    while b < SCRATCH - 0.01:
        m = int(0.25 * SR)
        x = np.arange(m) / SR
        kick = np.sin(2 * np.pi * (50 + 80 * np.exp(-x * 30)) * x) * np.exp(-x * 18) * 0.55
        place(mix, kick, b)
        bass_note = chords[(i // 4) % 4] - 12 + (7 if i % 2 else 0)
        bass = np.sin(2 * np.pi * mtof(bass_note) * x) * tone_env(m, 0.005, 0.1) * 0.22
        place(mix, bass, b)
        sn = rng.standard_normal(m) * np.exp(-x * 25) * 0.18 + np.sin(2 * np.pi * 190 * x) * np.exp(-x * 30) * 0.1
        place(mix, sn, b + beat / 2)
        # 아코디언 느낌 화음
        root = chords[(i // 4) % 4]
        triad = [root, root + (3 if root in (57, 52) else 4), root + 7]
        if root == 52:
            triad = [52, 56, 59]
        ch = sum(np.sign(np.sin(2 * np.pi * mtof(q + 12) * x)) for q in triad)
        place(mix, ch * tone_env(m, 0.01, 0.12) * 0.025, b + beat / 2)
        b += beat
        i += 1

    # 노래
    for s, d, mid, syl, _ in SONG:
        m = int((d + 0.05) * SR)
        x = np.arange(m) / SR
        f = mtof(mid)
        bend = np.where(x < 0.06, -1.0 + x / 0.06, 0.0)  # 꺾기: 반음 아래에서 올라감
        vib = np.clip((x - 0.15) / 0.2, 0, 1) * 0.35 * np.sin(2 * np.pi * 6 * x)
        f0 = f * 2 ** ((bend + vib) / 12)
        amp = tone_env(m, 0.03, 0.08) * 0.32
        amp[: int(0.04 * SR)] *= 0.35  # 'ㄴ' 비음
        place(mix, voice(f0, amp, "o" if "옹" in syl else "a"), s)
    # 클라이맥스 고음
    c0, c1 = CLIMAX
    m = int((c1 - c0) * SR)
    x = np.arange(m) / SR
    semis = 81 + 3 * np.clip((x - 1.0) / 0.6, 0, 1) + 2 * np.clip((x - 2.2) / 0.3, 0, 1)
    vib = (0.3 + 0.9 * x / (c1 - c0)) * np.sin(2 * np.pi * (6 + 2 * x) * x)
    crack_ = np.where((x > 1.9) & (x < 2.05), 5.0, 0.0) + np.where((x > 2.6) & (x < 2.7), -4.0, 0.0)
    f0 = 440 * 2 ** ((semis + vib + crack_ - 69) / 12)
    amp = np.clip(x / 0.3, 0, 1) * (0.28 + 0.12 * x / (c1 - c0))
    place(mix, voice(f0, amp, "a"), c0)
    # 창문 쨍
    m = int(0.5 * SR)
    x = np.arange(m) / SR
    glass = (rng.standard_normal(m) * 0.25 + sum(np.sin(2 * np.pi * fq * x) for fq in (3100, 4700, 6200)) * 0.08) * np.exp(-x * 9)
    place(mix, np.diff(glass, prepend=0), 12.6)

    # 레코드 긁는 소리 → 정적
    mix[int(SCRATCH * SR):] *= 0
    m = int(0.38 * SR)
    x = np.arange(m) / SR
    sweep = np.sin(2 * np.pi * np.cumsum(800 + 700 * np.sin(2 * np.pi * 9 * x)) / SR)
    scr = (sweep * 0.3 + rng.standard_normal(m) * 0.25) * np.exp(-x * 4)
    place(mix, np.diff(scr, prepend=0) * 1.5, SCRATCH)
    # 쏙! + 꿀꺽
    m = int(0.18 * SR)
    x = np.arange(m) / SR
    place(mix, np.sin(2 * np.pi * np.cumsum(700 * np.exp(-x * 18) + 150) / SR) * np.exp(-x * 14) * 0.6, STUFF)
    m = int(0.3 * SR)
    x = np.arange(m) / SR
    place(mix, np.sin(2 * np.pi * np.cumsum(140 + 260 * x) / SR) * np.exp(-x * 9) * 0.45, 14.8)
    # 냠냠 (오물오물)
    tk = 15.05
    while tk < 17.6:
        m = int(0.07 * SR)
        x = np.arange(m) / SR
        place(mix, (rng.standard_normal(m) * 0.12 + np.sin(2 * np.pi * 260 * x) * 0.15) * np.exp(-x * 45), tk)
        tk += 0.39
    # 콩이 등장 '띵'
    m = int(0.8 * SR)
    x = np.arange(m) / SR
    place(mix, (np.sin(2 * np.pi * 1318 * x) + 0.4 * np.sin(2 * np.pi * 2637 * x)) * np.exp(-x * 5) * 0.18, 16.6)
    # 엔딩 징글
    for k, mid in enumerate([72, 76, 79, 84]):
        m = int(0.22 * SR)
        x = np.arange(m) / SR
        sq = np.sign(np.sin(2 * np.pi * mtof(mid) * x)) * 0.06 + np.sin(2 * np.pi * mtof(mid) * x) * 0.1
        place(mix, sq * tone_env(m, 0.005, 0.1), 18.3 + k * 0.13)

    mix /= max(1e-9, np.max(np.abs(mix))) / 0.89
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def main():
    wav = HERE / "audio.wav"
    out = HERE / "munchi_concert.mp4"
    synth_audio(wav)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    p = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-crf", "18", "-preset", "medium",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)],
        stdin=subprocess.PIPE,
    )
    for f in range(int(DUR * FPS)):
        frame(ctx, f / FPS)
        surf.flush()
        p.stdin.write(bytes(surf.get_data()))
    p.stdin.close()
    p.wait()
    wav.unlink()
    print(out)


if __name__ == "__main__":
    main()
