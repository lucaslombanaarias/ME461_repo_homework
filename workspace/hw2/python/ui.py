"""Drawing helpers shared by the scenes.  Window is 960x600."""

import pygame

W, H = 960, 600

# The live LED mirror lives here on every screen; scenes keep clear of it.
MIRROR_RECT = pygame.Rect(766, 88, 154, 190)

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
_sizes = {}             # font object -> requested size, for fit_font
_background = None


def font(size, mono=False):
    key = (size, mono)
    if key not in _fonts:
        names = ("consolas,menlo,dejavusansmono,liberationmono,monospace" if mono
                 else "georgia,dejavuserif,liberationserif,timesnewroman,serif")
        _fonts[key] = pygame.font.SysFont(names, size)
        _sizes[_fonts[key]] = size
    return _fonts[key]


def _size_of(fnt):
    return _sizes.get(fnt, 22)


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


def fit_font(text, size, width, max_lines, mono=False, min_size=16):
    """The largest font size <= size at which text wraps to max_lines or fewer.
    Fonts differ between machines, so this keeps every line inside the box."""
    for sz in range(size, min_size - 1, -1):
        if len(wrap(text, font(sz, mono), width)) <= max_lines:
            return font(sz, mono)
    return font(min_size, mono)


def draw_text(surface, text, fnt, color, x, y, width=None, line_gap=4, max_lines=None):
    """Draw (optionally wrapped) text; returns the height used.

    With max_lines the font steps down (to 16 px) until the text fits, and
    anything still over is dropped rather than drawn over the box border.
    """
    if width and max_lines is not None:
        fnt = fit_font(text, _size_of(fnt), width, max_lines)
    lines = wrap(text, fnt, width) if width else text.split("\n")
    if max_lines is not None:
        lines = lines[:max_lines]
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


def draw_portrait(surface, rect, face="neutral", t=0.0):
    """RED's face: a photo of the board with an expression, or a drawn PCB.
    See portrait.py (imported lazily because it uses the colors above)."""
    import portrait
    portrait.draw_portrait(surface, rect, face, t)
