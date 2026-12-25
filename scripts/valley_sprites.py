"""
Starlight Valley pixel art (spec §6.7): territory backgrounds 64×36 and objects/creatures 32×32.

Built from shapes like scripts/decor_sprites.py; colours only from the palette (no black, the sky is
never darker than --outline).
"""

import math
import random
from pathlib import Path

from scripts.build_sprites import C, Grid

Cells = set[tuple[int, int]]
N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
W, H = 64, 36
TERRITORIES = (
    "first-arrival", "whispering-garden", "moonlit-observatory", "starlight-bridge",
    "hidden-sanctuary",
)  # fmt: skip


def ellipse(cx, cy, rx, ry, w=W, h=H) -> Cells:
    return {(x, y) for x in range(w) for y in range(h)
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1}  # fmt: skip


def polygon(points, w=W, h=H) -> Cells:
    cells = set()
    for x in range(w):
        for y in range(h):
            px, py, inside = x + 0.5, y + 0.5, False
            for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1], strict=True):
                if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
                    inside = not inside
            if inside:
                cells.add((x, y))
    return cells


def rect(x0, y0, x1, y1) -> Cells:
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def blob(g: Grid, cells: Cells, fill: str, outline: str | None, w=W, h=H) -> None:
    for c in cells:
        g[c] = fill
    if outline:
        for x, y in cells:
            for dx, dy in N4:
                n = (x + dx, y + dy)
                if n not in cells and 0 <= n[0] < w and 0 <= n[1] < h:
                    g[n] = outline


# ---- backgrounds ---------------------------------------------------------------------------


def sky(seed: int) -> Grid:
    g: Grid = {}
    bands = [(9, C["sky-deep"]), (17, C["sky-mid"]), (25, C["sky"]), (H, C["sky-mist"])]
    for x in range(W):
        for y in range(H):
            g[(x, y)] = next(color for limit, color in bands if y < limit)
    rng = random.Random(seed)
    for _ in range(26):
        x, y = rng.randrange(W), rng.randrange(20)
        g[(x, y)] = rng.choice([C["glow"], C["pearl"], C["sky-glow"]])
    for cx, cy, rx in ((10, 20, 6), (52, 14, 5), (30, 27, 8)):
        blob(g, ellipse(cx, cy, rx, 1.6), C["sky-glow"], None)
    return g


def island(g: Grid, cx: float, cy: float, rx: float, depth: float) -> Cells:
    rock = polygon(
        [
            (cx - rx, cy),
            (cx + rx, cy),
            (cx + rx * 0.3, cy + depth),
            (cx - rx * 0.2, cy + depth * 0.8),
        ]
    )
    blob(g, rock, C["mauve"], C["outline"])
    for x, y in rock:
        if (x + y) % 5 == 0:
            g[(x, y)] = C["haze"]
    top = ellipse(cx, cy, rx + 0.5, 2.2)
    blob(g, top, C["leaf"], C["leaf-dark"])
    for x, y in top:
        if y < cy - 0.5:
            g[(x, y)] = C["bud-green"]
    return top


def glow_plant(g: Grid, x: int, ground: int, height: int, color: str) -> None:
    for y in range(ground - height, ground):
        g[(x, y)] = C["stem"]
    g[(x - 1, ground - height - 1)] = color
    g[(x + 1, ground - height - 1)] = color
    g[(x, ground - height - 2)] = color
    g[(x, ground - height - 1)] = C["glow"]


def first_arrival() -> Grid:
    g = sky(1)
    island(g, 30, 24, 22, 11)
    for x in range(12, 46):  # a little path
        y = 24 + round(math.sin(x / 5))
        g[(x, y)] = C["pollen-soft"]
    for x in (16, 22, 37, 43):
        glow_plant(g, x, 23, 2, C["sky-glow"])
    for y in range(24, H):  # waterfall from the edge
        for x in (50, 51, 52):
            g[(x, y)] = C["waterfall"] if (y + x) % 3 else C["ice"]
    return g


def whispering_garden() -> Grid:
    g = sky(2)
    island(g, 32, 25, 25, 10)
    colors = [C["lavender"], C["crystal-pink"], C["sky-glow"], C["mint"]]
    for i, x in enumerate(range(10, 56, 4)):
        glow_plant(g, x, 24, 2 + (i * 7) % 5, colors[i % 4])
    return g


def moonlit_observatory() -> Grid:
    g = sky(3)
    blob(g, ellipse(12, 7, 4, 4), C["pearl"], C["haze"])
    for x, y in ellipse(14, 6, 3.4, 3.4):
        g[(x, y)] = C["sky-deep"]
    island(g, 36, 27, 20, 9)
    blob(g, rect(32, 12, 39, 25), C["lilac-light"], C["outline"])  # tower
    blob(g, {c for c in ellipse(35.5, 12, 5, 4) if c[1] < 12}, C["lavender"], C["outline"])
    for i in range(7):  # telescope
        g[(39 + i, 9 - i // 2)] = C["star"]
    for y in (15, 19):
        g[(35, y)] = C["glow"]
        g[(36, y)] = C["glow"]
    return g


def starlight_bridge() -> Grid:
    g = sky(4)
    island(g, 12, 24, 10, 9)
    island(g, 52, 22, 10, 9)
    for x in range(20, 45):
        y = 22 - round(5 * math.sin(math.pi * (x - 20) / 24))
        g[(x, y)] = C["waterfall"]
        g[(x, y + 1)] = C["glow"] if x % 3 == 0 else C["haze"]
    return g


def hidden_sanctuary() -> Grid:
    g = sky(5)
    blob(g, ellipse(32, 18, 16, 10), C["sky-glow"], None)  # soft golden glow
    for c in ellipse(32, 18, 10, 7):
        g[c] = C["glow"]
    island(g, 32, 27, 20, 8)
    for points, color in (([(24, 26), (27, 13), (30, 26)], C["crystal-pink"]),
                          ([(30, 26), (33, 9), (36, 26)], C["ice"]),
                          ([(36, 26), (39, 15), (42, 26)], C["crystal-pink"])):  # fmt: skip
        blob(g, polygon(points), color, C["amethyst"])
    return g


BACKGROUNDS = {
    "first-arrival": first_arrival, "whispering-garden": whispering_garden,
    "moonlit-observatory": moonlit_observatory, "starlight-bridge": starlight_bridge,
    "hidden-sanctuary": hidden_sanctuary,
}  # fmt: skip


# ---- objects and creatures (32×32) ----------------------------------------------------------


def e32(cx, cy, rx, ry) -> Cells:
    return ellipse(cx, cy, rx, ry, 32, 32)


def b32(g, cells, fill, outline) -> None:
    blob(g, cells, fill, outline, 32, 32)


def star_firefly() -> Grid:
    g: Grid = {}
    b32(g, e32(10, 12, 5, 4), C["ice"], C["haze"])
    b32(g, e32(22, 12, 5, 4), C["ice"], C["haze"])
    b32(g, e32(16, 17, 3.5, 6), C["lavender"], C["outline"])
    b32(g, e32(16, 23, 3, 3), C["glow"], C["star"])
    g[(15, 14)] = g[(17, 14)] = C["outline"]
    for x, y in ((6, 24), (26, 25), (24, 4), (8, 5)):
        g[(x, y)] = C["glow"]
    return g


def cloud_whale() -> Grid:
    g: Grid = {}
    body = e32(14, 17, 11, 7) | polygon([(23, 15), (30, 9), (29, 15), (31, 21), (23, 19)], 32, 32)
    b32(g, body, C["sky-glow"], C["outline"])
    for x, y in body:
        if y > 19:
            g[(x, y)] = C["pearl"]
    g[(8, 15)] = C["outline"]
    g[(8, 18)] = g[(9, 18)] = C["blossom"]
    for i, (x, y) in enumerate(((13, 7), (14, 5), (12, 5), (15, 3))):  # water spout
        g[(x, y)] = C["waterfall"] if i % 2 else C["ice"]
    return g


def moon_owl() -> Grid:
    g: Grid = {}
    b32(g, e32(16, 18, 9, 10), C["lavender"], C["outline"])
    b32(g, polygon([(8, 10), (10, 4), (13, 9)], 32, 32), C["lavender"], C["outline"])
    b32(g, polygon([(19, 9), (22, 4), (24, 10)], 32, 32), C["lavender"], C["outline"])
    for cx in (12, 20):
        b32(g, e32(cx, 14, 3, 3), C["glow"], C["outline"])
        g[(cx, 14)] = C["outline"]
    g[(16, 18)] = g[(16, 19)] = C["star"]
    for x, y in e32(16, 23, 5, 4):
        g[(x, y)] = C["lilac-light"]
    return g


def lantern() -> Grid:
    g: Grid = {}
    for y in range(2, 8):
        g[(16, y)] = C["outline"]
    b32(g, rect(11, 8, 20, 10), C["star"], C["outline"])
    b32(g, rect(12, 12, 19, 24), C["glow"], C["outline"])
    for y in range(12, 25):
        g[(15, y)] = g[(16, y)] = C["star"] if y % 4 == 0 else C["glow"]
    b32(g, rect(11, 26, 20, 27), C["star"], C["outline"])
    return g


def star_bell() -> Grid:
    g: Grid = {}
    bell = polygon([(9, 24), (12, 10), (16, 6), (20, 10), (23, 24)], 32, 32)
    b32(g, bell, C["star"], C["outline"])
    for x, y in bell:
        if x < 13:
            g[(x, y)] = C["pollen-soft"]
    b32(g, e32(16, 26, 2, 2), C["glow"], C["outline"])
    for x, y in ((5, 8), (27, 6), (26, 18), (4, 20)):
        g[(x, y)] = C["glow"]
    return g


def telescope() -> Grid:
    g: Grid = {}
    tube = polygon([(5, 18), (24, 6), (27, 10), (8, 22)], 32, 32)
    b32(g, tube, C["lilac-light"], C["outline"])
    b32(g, polygon([(22, 7), (26, 4), (29, 9), (25, 11)], 32, 32), C["star"], C["outline"])
    for i in range(10):
        g[(15 - i // 2, 18 + i)] = C["outline"]
        g[(17 + i // 2, 18 + i)] = C["outline"]
        g[(16, 18 + i)] = C["outline"]
    return g


def glow_flower() -> Grid:
    g: Grid = {}
    for y in range(14, 28):
        g[(16, y)] = C["stem"]
    b32(g, e32(12, 22, 3, 1.5), C["leaf"], C["leaf-dark"])
    b32(g, e32(20, 19, 3, 1.5), C["leaf"], C["leaf-dark"])
    for cx, cy in ((16, 7), (11, 11), (21, 11), (16, 14)):
        b32(g, e32(cx, cy, 3, 3), C["crystal-pink"], C["amethyst"])
    b32(g, e32(16, 11, 2.5, 2.5), C["glow"], None)
    return g


def secret_star() -> Grid:
    g: Grid = {}
    star = polygon([(16, 3), (19, 12), (29, 12), (21, 18), (24, 28), (16, 22), (8, 28), (11, 18),
                    (3, 12), (13, 12)], 32, 32)  # fmt: skip
    b32(g, star, C["glow"], C["star"])
    g[(14, 12)] = g[(15, 11)] = C["pearl"]
    return g


OBJECTS = {
    "star-firefly": star_firefly, "cloud-whale": cloud_whale, "moon-owl": moon_owl,
    "lantern": lantern, "star-bell": star_bell, "telescope": telescope, "glow-flower": glow_flower,
    "secret-star": secret_star,
}  # fmt: skip


def build_valley(out: Path, to_svg) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for code, draw in BACKGROUNDS.items():
        (out / code).mkdir(exist_ok=True)
        (out / code / "background.svg").write_text(to_svg(draw(), W, view=f"0 0 {W} {H}"),
                                                   encoding="utf-8")  # fmt: skip
    (out / "objects").mkdir(exist_ok=True)
    symbols = []
    for code, draw in OBJECTS.items():
        grid = draw()
        (out / "objects" / f"{code}.svg").write_text(to_svg(grid, 32), encoding="utf-8")
        symbols.append(to_svg(grid, 32, f"valley-{code}"))
    (out / "sprite.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" style="display:none" aria-hidden="true">'
        + "".join(symbols) + "</svg>\n", encoding="utf-8",
    )  # fmt: skip
