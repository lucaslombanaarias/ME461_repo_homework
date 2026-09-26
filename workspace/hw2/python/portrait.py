"""RED's portrait: the board photo as a head on an anime-style body, with an
expression drawn over the board.

Two looks, picked on the title screen (key B) or with --look:
  "guy"   data/assets/body_guy.png
  "girl"  data/assets/body_girl.png
The sprites are drawings with a blank head; the board covers it.  Without a
sprite file a simple drawn body (hoodie or blouse under a lab coat) is used.

The photo lives at data/assets/board.png (any size; scaled to fit) and
data/assets/board_face.json can move the eyes/mouth, as fractions of the
head:  {"eye_l": [x, y], "eye_r": [x, y], "mouth": [x, y], "scale": 1.0}
Without a photo a drawn PCB is used as the head.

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

# Character is drawn in this box; the head (board photo) sits at HEAD.
CW, CH = 240, 320
HEAD = pygame.Rect(45, 14, 150, 150)          # with the drawn fallback body
HEAD_SPRITE = pygame.Rect(56, 2, 128, 128)    # with a sprite: covers its blank head
SPRITE_PATHS = {"guy": os.path.join(ASSETS, "body_guy.png"), "girl": os.path.join(ASSETS, "body_girl.png")}
SPRITE_SIZE, SPRITE_POS = (312, 418), (-36, 0)   # sprite scaled and shifted so the bust fills the box
BODIES = {
    "guy": {"hair": (42, 28, 22), "shirt": (44, 50, 66), "shirt2": (35, 40, 56)},
    "girl": {"hair": (31, 27, 43), "shirt": (95, 144, 150), "shirt2": (76, 118, 123)},
}
LOOKS = list(BODIES)
COAT, COAT2, LINE, CABLE, CABLE2, BADGE = (236, 229, 218), (217, 208, 195), (26, 15, 18), (141, 147, 159), (92, 97, 107), (243, 239, 232)

body = "guy"
_photo = None           # original surface, or False once we know there is none
_heads = {}             # head size -> photo scaled to it
_anchors = None
_sprites = {}           # look -> scaled sprite surface, or False when the file is missing


def set_body(name):
    global body
    if name not in BODIES:
        raise ValueError(f"unknown look {name!r}; options: {LOOKS}")
    body = name


def toggle_body():
    set_body(LOOKS[(LOOKS.index(body) + 1) % len(LOOKS)])
    return body


def reset_cache():
    global _photo, _heads, _anchors, _sprites
    _photo, _heads, _anchors, _sprites = None, {}, None, {}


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


def _head_image(size):
    if size not in _heads:
        _heads[size] = pygame.transform.smoothscale(_load_photo(), size)
    return _heads[size]


def _sprite(look):
    if look not in _sprites:
        _sprites[look] = False
        path = SPRITE_PATHS.get(look)
        if path and os.path.exists(path):
            try:
                _sprites[look] = pygame.transform.smoothscale(pygame.image.load(path), SPRITE_SIZE)
            except pygame.error as e:
                print(f"could not load {path}: {e}")
    return _sprites[look]


def head_rect():
    return HEAD_SPRITE if _sprite(body) else HEAD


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


# -- drawing ----------------------------------------------------------------

def _poly(surface, pts, fill, line=LINE, width=2):
    if fill:
        pygame.draw.polygon(surface, fill, pts)
    if line:
        pygame.draw.polygon(surface, line, pts, width)


def _body_back(g, B):
    hx, hy, hw = HEAD.x, HEAD.y, HEAD.w
    if body == "guy":
        # short spiky hair over the top edge of the board, hood behind the shoulders
        _poly(g, [(hx + 6, hy + 40), (hx + 10, hy + 6), (hx + 26, hy - 14), (hx + 40, hy + 4), (hx + 58, hy - 20), (hx + 74, hy + 2),
                  (hx + 92, hy - 18), (hx + 108, hy + 4), (hx + 126, hy - 12), (hx + 140, hy + 8), (hx + hw - 6, hy + 40)], B["hair"])
        hood = pygame.Rect(46, 166, 148, 60)
        pygame.draw.ellipse(g, B["shirt2"], hood)
        pygame.draw.ellipse(g, LINE, hood, 2)
    else:
        # long hair behind the board, down to the shoulders
        _poly(g, [(hx - 4, hy + 60), (hx + 2, hy + 14), (hx + 22, hy - 12), (hx + 52, hy - 22), (hx + 75, hy - 26), (hx + 98, hy - 22),
                  (hx + 128, hy - 12), (hx + 148, hy + 14), (hx + hw + 4, hy + 60), (hx + hw + 14, hy + 130), (hx + hw + 22, hy + 200),
                  (hx + hw + 4, hy + 214), (hx + hw - 16, hy + 170), (hx + hw - 20, hy + 120), (hx + 20, hy + 120), (hx + 16, hy + 170),
                  (hx - 4, hy + 214), (hx - 22, hy + 200), (hx - 14, hy + 130)], B["hair"])
        cx, cy, a = hx + 132, hy + 46, -0.5
        c, s = math.cos(a), math.sin(a)
        clip = [(cx + x * c - y * s, cy + x * s + y * c) for x, y in ((-14, -4), (14, -4), (14, 4), (-14, 4))]
        _poly(g, clip, (255, 86, 72), LINE, 1)


def _body_front(g, B):
    # neck: a ribbon cable
    _poly(g, [(106, 158), (134, 158), (136, 186), (104, 186)], CABLE)
    for i in range(5):
        pygame.draw.line(g, CABLE2, (110 + i * 5, 160), (110 + i * 5, 184), 1)
    # shirt / hoodie / blouse under the coat
    _poly(g, [(62, 200), (104, 182), (120, 196), (136, 182), (178, 200), (188, 320), (52, 320)], B["shirt"])
    if body == "guy":
        for x, dx in ((112, -4), (128, 4)):
            pygame.draw.line(g, (201, 204, 212), (x, 196), (x + dx, 250), 2)      # drawstrings
    else:
        _poly(g, [(104, 182), (120, 198), (136, 182), (142, 194), (120, 214), (98, 194)], BADGE, LINE, 1)   # collar
        pygame.draw.line(g, (43, 43, 51), (96, 198), (112, 262), 2)             # lanyard
        pygame.draw.line(g, (43, 43, 51), (144, 198), (128, 262), 2)
        _poly(g, [(106, 258), (134, 258), (134, 296), (106, 296)], BADGE, LINE, 1)
        _poly(g, [(106, 258), (134, 258), (134, 268), (106, 268)], (255, 86, 72), None)
        f = ui.font(9, mono=True)
        for i, txt in enumerate(("ME 461", "LAB")):
            img = f.render(txt, True, (43, 43, 51))
            g.blit(img, img.get_rect(center=(120, 277 + i * 10)))
    # open lab coat: two halves with lapels, a pocket and a pen
    _poly(g, [(62, 200), (98, 186), (92, 320), (22, 320), (30, 236)], COAT)
    _poly(g, [(178, 200), (142, 186), (148, 320), (218, 320), (210, 236)], COAT)
    _poly(g, [(98, 186), (110, 214), (92, 250), (86, 214)], COAT2, LINE, 1)
    _poly(g, [(142, 186), (130, 214), (148, 250), (154, 214)], COAT2, LINE, 1)
    _poly(g, [(40, 256), (66, 256), (66, 286), (40, 286)], None, LINE, 1)
    _poly(g, [(44, 246), (49, 246), (49, 262), (44, 262)], (58, 109, 176), LINE, 1)


def _drawn_head(g, head):
    """Fallback head when there is no photo: a small PCB."""
    pygame.draw.rect(g, ui.PCB, head, border_radius=10)
    for cx in (head.x + 12, head.right - 12):
        for cy in (head.y + 12, head.bottom - 12):
            pygame.draw.circle(g, (32, 24, 26), (cx, cy), 5)
            pygame.draw.circle(g, (200, 170, 120), (cx, cy), 5, 1)
    for i in range((head.w - 56) // 16):
        pygame.draw.rect(g, (200, 170, 120), (head.x + 28 + i * 16, head.bottom - 24, 5, 12))
    g.blit(ui.font(10, mono=True).render("RED 200MHz", True, ui.SILK), (head.x + 16, head.y + 20))


def render_character(face="neutral", t=0.0):
    """The whole character on a transparent CW x CH surface."""
    g = pygame.Surface((CW, CH), pygame.SRCALPHA)
    sprite = _sprite(body)
    if sprite:
        g.blit(sprite, SPRITE_POS)
    else:
        B = BODIES[body]
        _body_back(g, B)
        _body_front(g, B)
    head = head_rect()
    if _load_photo():
        g.blit(_head_image(head.size), head)
    else:
        _drawn_head(g, head)
    pygame.draw.rect(g, LINE, head, 2, border_radius=10)
    a = anchors()
    s = head.w / 240.0 * float(a.get("scale", 1.0))
    pt = lambda f: (head.x + int(f[0] * head.w), head.y + int(f[1] * head.h))  # noqa: E731
    draw_features(g, pt(a["eye_l"]), pt(a["eye_r"]), pt(a["mouth"]), s, face, t, outline=True)
    return g


def draw_portrait(surface, rect, face="neutral", t=0.0):
    """Draw the character fitted inside rect (aspect kept, centred)."""
    rect = pygame.Rect(rect)
    ui.draw_panel(surface, rect, ui.PANEL, ui.PCB_EDGE, 16)
    k = min((rect.w - 8) / CW, (rect.h - 8) / CH)
    size = (max(1, int(CW * k)), max(1, int(CH * k)))
    img = render_character(face, t)
    if size != (CW, CH):
        img = pygame.transform.smoothscale(img, size)
    surface.blit(img, img.get_rect(center=rect.center))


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
