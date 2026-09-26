"""RED's portrait: a photo of the real board with an expression drawn on top,
or a drawn PCB when no photo is present.

Drop a photo at data/assets/board.png (any size; it is scaled to fit) and
optionally data/assets/board_face.json to say where the face goes, as
fractions of the image:

    {"eye_l": [0.36, 0.42], "eye_r": [0.64, 0.42], "mouth": [0.50, 0.62], "scale": 1.0}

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
DEFAULT_ANCHORS = {"eye_l": [0.36, 0.42], "eye_r": [0.64, 0.42], "mouth": [0.50, 0.62], "scale": 1.0}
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
                _photo = pygame.image.load(PHOTO_PATH).convert_alpha()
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
        k = min(rect.w / pw, rect.h / ph)
        _scaled[key] = pygame.transform.smoothscale(photo, (max(1, int(pw * k)), max(1, int(ph * k))))
    return _scaled[key]


def draw_portrait(surface, rect, face="neutral", t=0.0):
    rect = pygame.Rect(rect)
    photo = _load_photo()
    if photo:
        img = _fit(photo, rect)
        pos = img.get_rect(center=rect.center)
        ui.draw_panel(surface, rect, ui.PANEL, ui.PCB_EDGE, 16)
        surface.blit(img, pos)
        a = anchors()
        ex_l = (pos.x + int(a["eye_l"][0] * pos.w), pos.y + int(a["eye_l"][1] * pos.h))
        ex_r = (pos.x + int(a["eye_r"][0] * pos.w), pos.y + int(a["eye_r"][1] * pos.h))
        mouth = (pos.x + int(a["mouth"][0] * pos.w), pos.y + int(a["mouth"][1] * pos.h))
        s = pos.w / 240.0 * float(a.get("scale", 1.0))
        draw_features(surface, ex_l, ex_r, mouth, s, face, t, outline=True)
        return

    ui.draw_panel(surface, rect, ui.PCB, ui.PCB_EDGE, 16)
    # Mounting holes, pin header and silkscreen so it reads as a PCB
    for cx in (rect.x + 16, rect.right - 16):
        for cy in (rect.y + 16, rect.bottom - 16):
            pygame.draw.circle(surface, (32, 24, 26), (cx, cy), 6)
            pygame.draw.circle(surface, (200, 170, 120), (cx, cy), 6, 1)
    pins_y = rect.bottom - 34
    for i in range((rect.w - 64) // 16):
        pygame.draw.rect(surface, (200, 170, 120), (rect.x + 32 + i * 16, pins_y, 6, 16))
    if rect.w >= 200:
        surface.blit(ui.font(12, mono=True).render("RED  200MHz  C28x", True, ui.SILK), (rect.x + 24, rect.y + 32))
    s = rect.w / 240.0
    cx, cy = rect.centerx, rect.centery - int(10 * s)
    eye_dx = int(42 * s)
    draw_features(surface, (cx - eye_dx, cy), (cx + eye_dx, cy), (cx, cy + int(44 * s)), s, face, t)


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
