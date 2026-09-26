"""Drawing helpers shared by the scenes.  Window is 960x600."""

import math

import pygame

W, H = 960, 600

BG_TOP = (30, 18, 26)
BG_BOTTOM = (10, 7, 12)
PANEL = (36, 24, 31)
PANEL_BORDER = (118, 58, 70)
TEXT = (238, 228, 222)
DIM = (150, 134, 136)
ACCENT = (255, 84, 72)
ACCENT_DARK = (150, 42, 44)
CARD = (46, 30, 37)
CARD_HELD = (128, 46, 52)
CARD_DISABLED = (28, 22, 25)
PCB = (112, 22, 28)
PCB_EDGE = (176, 64, 66)
SILK = (222, 210, 200)

_fonts = {}
_background = None


def font(size, mono=False):
    key = (size, mono)
    if key not in _fonts:
        names = ("consolas,menlo,dejavusansmono,liberationmono,monospace" if mono
                 else "georgia,dejavuserif,liberationserif,timesnewroman,serif")
        _fonts[key] = pygame.font.SysFont(names, size)
    return _fonts[key]


def wrap(text, fnt, width):
    """Word-wrap text to a pixel width; explicit newlines are kept."""
    lines = []
    for para in text.split("\n"):
        current = ""
        for word in para.split(" "):
            trial = (current + " " + word).strip()
            if not current or fnt.size(trial)[0] <= width:
                current = trial
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def draw_text(surface, text, fnt, color, x, y, width=None, line_gap=4):
    """Draw (optionally wrapped) text; returns the height used."""
    lines = wrap(text, fnt, width) if width else text.split("\n")
    step = fnt.get_linesize() + line_gap
    for i, line in enumerate(lines):
        if line:
            surface.blit(fnt.render(line, True, color), (x, y + i * step))
    return len(lines) * step


def draw_background(surface):
    global _background
    if _background is None or _background.get_size() != surface.get_size():
        _background = pygame.Surface(surface.get_size())
        w, h = _background.get_size()
        for y in range(h):
            t = y / max(1, h - 1)
            c = [int(BG_TOP[i] * (1 - t) + BG_BOTTOM[i] * t) for i in range(3)]
            pygame.draw.line(_background, c, (0, y), (w, y))
    surface.blit(_background, (0, 0))


def draw_panel(surface, rect, fill=PANEL, border=PANEL_BORDER, radius=10):
    rect = pygame.Rect(rect)
    pygame.draw.rect(surface, fill, rect, border_radius=radius)
    pygame.draw.rect(surface, border, rect, 2, border_radius=radius)


def draw_header(surface, title, status=""):
    surface.blit(font(16, mono=True).render(title.upper(), True, ACCENT), (40, 22))
    if status:
        img = font(14, mono=True).render(status, True, DIM)
        surface.blit(img, img.get_rect(midtop=(W // 2, 24)))


def draw_sync_meter(surface, x, y, value, maximum=16):
    surface.blit(font(14, mono=True).render("SYNC", True, DIM), (x, y))
    px = x + 50
    for i in range(maximum):
        r = pygame.Rect(px + i * 11, y + 2, 8, 13)
        pygame.draw.rect(surface, ACCENT if i < value else CARD, r, border_radius=2)
    surface.blit(font(14, mono=True).render(f"{value}/{maximum}", True, DIM), (px + maximum * 11 + 8, y))


def draw_choice_card(surface, rect, index, label, held=False, enabled=True):
    rect = pygame.Rect(rect)
    fill = CARD_DISABLED if not enabled else (CARD_HELD if held else CARD)
    border = ACCENT if (held and enabled) else PANEL_BORDER
    draw_panel(surface, rect, fill, border, 8)
    tag = font(18, mono=True).render(f"[{index}]", True, ACCENT if enabled else DIM)
    surface.blit(tag, (rect.x + 12, rect.y + (rect.h - tag.get_height()) // 2))
    fnt = font(19)
    lines = wrap(label, fnt, rect.w - 70)[:2]
    total = len(lines) * fnt.get_linesize()
    ty = rect.y + (rect.h - total) // 2
    for i, line in enumerate(lines):
        surface.blit(fnt.render(line, True, TEXT if enabled else DIM), (rect.x + 54, ty + i * fnt.get_linesize()))


def draw_hint(surface, text, cx, y, blink_t=None):
    if blink_t is not None and int(blink_t * 2) % 2:
        return
    img = font(15, mono=True).render(text, True, DIM)
    surface.blit(img, img.get_rect(midtop=(cx, y)))


# -- RED's portrait ---------------------------------------------------------
# Placeholder drawn face until the photo overlays exist.  The face name comes
# from the story node ("face": "happy" etc.) and falls back to neutral.

def draw_portrait(surface, rect, face="neutral", t=0.0):
    rect = pygame.Rect(rect)
    draw_panel(surface, rect, PCB, PCB_EDGE, 16)
    # Mounting holes, pin header and silkscreen so it reads as a PCB
    for cx in (rect.x + 16, rect.right - 16):
        for cy in (rect.y + 16, rect.bottom - 16):
            pygame.draw.circle(surface, (32, 24, 26), (cx, cy), 6)
            pygame.draw.circle(surface, (200, 170, 120), (cx, cy), 6, 1)
    pins_y = rect.bottom - 34
    for i in range((rect.w - 64) // 16):
        pygame.draw.rect(surface, (200, 170, 120), (rect.x + 32 + i * 16, pins_y, 6, 16))
    if rect.w >= 200:
        surface.blit(font(12, mono=True).render("RED  200MHz  C28x", True, SILK), (rect.x + 24, rect.y + 32))

    s = rect.w / 240.0                # face features scale with the portrait
    cx, cy = rect.centerx, rect.centery - int(10 * s)
    eye_dx, eye_w, r = int(42 * s), int(22 * s), max(3, int(8 * s))
    stroke = max(2, int(4 * s))
    blink = (t % 4.0) > 3.85          # blink every 4 s

    def eye(x, y):
        if blink or face == "sleepy":
            pygame.draw.line(surface, SILK, (x - eye_w // 2, y), (x + eye_w // 2, y), stroke)
        elif face == "surprised":
            pygame.draw.circle(surface, SILK, (x, y), int(14 * s), max(2, int(3 * s)))
            pygame.draw.circle(surface, SILK, (x, y), max(2, int(5 * s)))
        elif face == "heart":
            _heart(surface, x, y, max(6, int(12 * s)), ACCENT)
        elif face == "happy":
            pygame.draw.arc(surface, SILK, (x - int(12 * s), y - int(10 * s), int(24 * s), int(20 * s)),
                            0, math.pi, stroke)
        else:
            pygame.draw.circle(surface, SILK, (x, y), r)

    eye(cx - eye_dx, cy)
    eye(cx + eye_dx, cy)

    if face == "angry":
        for sign in (-1, 1):
            ex = cx + sign * eye_dx
            pygame.draw.line(surface, SILK, (ex + sign * int(14 * s), cy - int(22 * s)),
                             (ex - sign * int(12 * s), cy - int(12 * s)), stroke)
    elif face == "question":
        pygame.draw.line(surface, SILK, (cx + eye_dx - int(14 * s), cy - int(24 * s)),
                         (cx + eye_dx + int(14 * s), cy - int(20 * s)), stroke)

    my = cy + int(44 * s)
    if face in ("happy", "heart"):
        pygame.draw.arc(surface, SILK, (cx - int(30 * s), my - int(20 * s), int(60 * s), int(30 * s)),
                        math.pi, 2 * math.pi, stroke)
    elif face == "angry":
        pygame.draw.arc(surface, SILK, (cx - int(26 * s), my, int(52 * s), int(26 * s)), 0, math.pi, stroke)
    elif face == "surprised":
        pygame.draw.circle(surface, SILK, (cx, my + int(4 * s)), int(10 * s), max(2, int(3 * s)))
    elif face == "sleepy":
        pygame.draw.line(surface, SILK, (cx - int(12 * s), my + 2), (cx + int(12 * s), my + 2), stroke)
    else:
        pygame.draw.line(surface, SILK, (cx - int(22 * s), my), (cx + int(22 * s), my), stroke)

    if face in ("heart", "happy", "surprised"):
        for bx in (cx - eye_dx - int(8 * s), cx + eye_dx + int(8 * s)):
            pygame.draw.circle(surface, (210, 80, 90), (bx, cy + int(22 * s)), max(4, int(9 * s)))


def _heart(surface, x, y, s, color):
    pygame.draw.circle(surface, color, (x - s // 2, y - s // 4), s // 2)
    pygame.draw.circle(surface, color, (x + s // 2, y - s // 4), s // 2)
    pygame.draw.polygon(surface, color, [(x - s, y - s // 4 + 1), (x + s, y - s // 4 + 1), (x, y + s)])
