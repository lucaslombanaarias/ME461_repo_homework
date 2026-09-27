"""RED's portrait: the board photo with an expression drawn on top.

The photo lives at data/assets/board.png (any size; scaled to fit the
portrait box) and data/assets/board_face.json can move the eyes/mouth, as
fractions of the image:
    {"eye_l": [x, y], "eye_r": [x, y], "mouth": [x, y], "scale": 1.0}
Without a photo a drawn PCB is used.

Faces: neutral, happy, heart, angry, surprised, sleepy, question.
"""

import json
import math
import os

import pygame

import ui

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "assets")
PHOTO_PATH = os.path.join(ASSETS, "board.png")
FACE_PATH = os.path.join(ASSETS, "board_face.json")
DEFAULT_ANCHORS = {"eye_l": [0.40, 0.44], "eye_r": [0.60, 0.44], "mouth": [0.50, 0.66], "scale": 0.85}
OUTLINE = (20, 10, 12)

_photo = None           # original surface, or False once we know there is none
_scaled = {}            # (w, h) -> scaled photo
_anchors = None


def reset_cache():
    global _photo, _scaled, _anchors
    _photo, _scaled, _anchors = None, {}, None


def _load_photo():
    global _photo
    if _photo is None:
        _photo = False
        if os.path.exists(PHOTO_PATH):
            try:
                _photo = pygame.image.load(PHOTO_PATH)
            except pygame.error as e:
                print(f"could not load {PHOTO_PATH}: {e}")
    return _photo


def anchors():
    global _anchors
    if _anchors is None:
        _anchors = dict(DEFAULT_ANCHORS)
        if os.path.exists(FACE_PATH):
            try:
                with open(FACE_PATH, encoding="utf-8") as f:
                    _anchors.update(json.load(f))
            except (OSError, ValueError) as e:
                print(f"ignoring {FACE_PATH}: {e}")
    return _anchors


def _fit(photo, rect):
    key = rect.size
    if key not in _scaled:
        pw, ph = photo.get_size()
        k = min((rect.w - 8) / pw, (rect.h - 8) / ph)
        _scaled[key] = pygame.transform.smoothscale(photo, (max(1, int(pw * k)), max(1, int(ph * k))))
    return _scaled[key]


def draw_portrait(surface, rect, face="neutral", t=0.0):
    rect = pygame.Rect(rect)
    ui.draw_panel(surface, rect, ui.PANEL, ui.PCB_EDGE, 16)
    photo = _load_photo()
    if photo:
        img = _fit(photo, rect)
        head = img.get_rect(center=rect.center)
        surface.blit(img, head)
    else:
        head = rect.inflate(-16, -16)
        _drawn_head(surface, head)
    a = anchors()
    s = head.w / 240.0 * float(a.get("scale", 1.0))
    pt = lambda f: (head.x + int(f[0] * head.w), head.y + int(f[1] * head.h))  # noqa: E731
    draw_features(surface, pt(a["eye_l"]), pt(a["eye_r"]), pt(a["mouth"]), s, face, t, outline=True)


def _drawn_head(g, head):
    """Fallback when there is no photo: a small PCB."""
    pygame.draw.rect(g, ui.PCB, head, border_radius=10)
    for cx in (head.x + 12, head.right - 12):
        for cy in (head.y + 12, head.bottom - 12):
            pygame.draw.circle(g, (32, 24, 26), (cx, cy), 5)
            pygame.draw.circle(g, (200, 170, 120), (cx, cy), 5, 1)
    for i in range(max(0, (head.w - 56) // 16)):
        pygame.draw.rect(g, (200, 170, 120), (head.x + 28 + i * 16, head.bottom - 24, 5, 12))
    if head.w >= 120:
        g.blit(ui.font(10, mono=True).render("RED 200MHz", True, ui.SILK), (head.x + 16, head.y + 20))


def draw_features(surface, eye_l, eye_r, mouth, s, face, t, outline=False):
    """Eyes at eye_l/eye_r, mouth centre at mouth; s scales feature sizes."""
    eye_w, r = int(22 * s), max(3, int(8 * s))
    stroke = max(2, int(4 * s))
    blink = (t % 4.0) > 3.85          # blink every 4 s
    passes = [(OUTLINE, 3)] if outline else []
    passes.append((ui.SILK, 0))

    def line(a, b, color, extra):
        pygame.draw.line(surface, color, a, b, stroke + extra)

    def circle(c, rad, color, extra, width=0):
        pygame.draw.circle(surface, color, c, rad + extra, width + extra if width else 0)

    def arc(box, a0, a1, color, extra):
        x, y, w, h = box
        pygame.draw.arc(surface, color, (x - extra, y - extra, w + 2 * extra, h + 2 * extra), a0, a1, stroke + extra)

    for color, extra in passes:
        for (x, y) in (eye_l, eye_r):
            if blink or face == "sleepy":
                line((x - eye_w // 2, y), (x + eye_w // 2, y), color, extra)
            elif face == "surprised":
                circle((x, y), int(14 * s), color, extra, max(2, int(3 * s)))
                circle((x, y), max(2, int(5 * s)), color, extra)
            elif face == "heart":
                _heart(surface, x, y, max(6, int(12 * s)) + extra, ui.ACCENT if color is ui.SILK else color)
            elif face == "happy":
                arc((x - int(12 * s), y - int(10 * s), int(24 * s), int(20 * s)), 0, math.pi, color, extra)
            else:
                circle((x, y), r, color, extra)

        if face == "angry":
            for (x, y), sign in ((eye_l, -1), (eye_r, 1)):
                line((x + sign * int(14 * s), y - int(22 * s)), (x - sign * int(12 * s), y - int(12 * s)), color, extra)
        elif face == "question":
            x, y = eye_r
            line((x - int(14 * s), y - int(24 * s)), (x + int(14 * s), y - int(20 * s)), color, extra)

        mx, my = mouth
        if face in ("happy", "heart"):
            arc((mx - int(30 * s), my - int(20 * s), int(60 * s), int(30 * s)), math.pi, 2 * math.pi, color, extra)
        elif face == "angry":
            arc((mx - int(26 * s), my, int(52 * s), int(26 * s)), 0, math.pi, color, extra)
        elif face == "surprised":
            circle((mx, my + int(4 * s)), int(10 * s), color, extra, max(2, int(3 * s)))
        elif face == "sleepy":
            line((mx - int(12 * s), my + 2), (mx + int(12 * s), my + 2), color, extra)
        else:
            line((mx - int(22 * s), my), (mx + int(22 * s), my), color, extra)

    if face in ("heart", "happy", "surprised"):
        for (x, y), sign in ((eye_l, -1), (eye_r, 1)):
            pygame.draw.circle(surface, (210, 80, 90), (x + sign * int(8 * s), y + int(22 * s)), max(4, int(9 * s)))


def _heart(surface, x, y, size, color):
    pygame.draw.circle(surface, color, (x - size // 2, y - size // 4), size // 2)
    pygame.draw.circle(surface, color, (x + size // 2, y - size // 4), size // 2)
    pygame.draw.polygon(surface, color, [(x - size, y - size // 4 + 1), (x + size, y - size // 4 + 1), (x, y + size)])
