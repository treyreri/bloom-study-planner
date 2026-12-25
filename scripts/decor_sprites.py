"""
Decor sprites of spec 6.5 drawn from simple shapes on a 32×32 grid.

Each shape is a set of cells; `blob` fills it and puts a warm outline (never black) on the cells
around it, which keeps the pixel art clean without hand-typed maps.
"""

import math

from scripts.build_sprites import C, Grid

Cells = set[tuple[int, int]]
N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def ellipse(cx: float, cy: float, rx: float, ry: float) -> Cells:
    return {
        (x, y)
        for x in range(32)
        for y in range(32)
        if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1
    }


def rect(x0: int, y0: int, x1: int, y1: int) -> Cells:
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def polygon(points: list[tuple[float, float]]) -> Cells:
    """Cells whose centre lies inside the polygon (even-odd rule)."""
    cells = set()
    for x in range(32):
        for y in range(32):
            px, py, inside = x + 0.5, y + 0.5, False
            for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1], strict=True):
                if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
                    inside = not inside
            if inside:
                cells.add((x, y))
    return cells


def blob(grid: Grid, cells: Cells, fill: str, outline: str | None) -> None:
    for cell in cells:
        grid[cell] = fill
    if outline:
        for x, y in cells:
            for dx, dy in N4:
                n = (x + dx, y + dy)
                if n not in cells and 0 <= n[0] < 32 and 0 <= n[1] < 32:
                    grid[n] = outline


def dots(grid: Grid, cells, color: str) -> None:
    for cell in cells:
        grid[cell] = color


def water_lily() -> Grid:
    g: Grid = {}
    leaf = ellipse(16, 23, 13, 5) - polygon([(16, 23), (21, 31), (25, 31)])
    blob(g, leaf, C["leaf"], C["leaf-dark"])
    dots(g, [(x, 25) for x in range(7, 13)], C["leaf-dark"])
    for cx, cy, rx, ry in ((9, 18, 4.5, 3), (23, 18, 4.5, 3), (12, 14, 3, 5), (20, 14, 3, 5),
                           (16, 12, 3, 6.5)):  # fmt: skip
        blob(g, ellipse(cx, cy, rx, ry), C["blossom"], C["blossom-line"])
    for cx, cy in ((12, 13), (20, 13), (16, 10)):
        g[(cx, cy)] = C["sakura"]
    blob(g, ellipse(16, 18, 2.5, 2), C["outline-raspberry"], None)
    g[(16, 17)] = C["accent"]
    return g


def pearl_shell() -> Grid:
    g: Grid = {}
    lower = {c for c in ellipse(16, 18, 12, 8) if c[1] >= 18}
    blob(g, lower, C["sakura"], C["outline"])
    upper = {c for c in ellipse(16, 17, 12, 10) if c[1] < 17}
    blob(g, upper, C["lilac-light"], C["outline"])
    for x in (8, 12, 16, 20, 24):  # ribs
        for y in range(10, 17):
            if (x, y) in upper and abs(x - 16) * 0.6 + 9 < y + 2:
                g[(x, y)] = C["lavender"]
    dots(g, [(x, 17) for x in range(5, 28)], C["mint"])
    blob(g, ellipse(16, 18.5, 3, 3), C["pearl"], C["lavender"])
    g[(15, 17)] = C["ice"]
    dots(g, [(5, 5), (4, 6), (6, 6), (5, 7), (26, 4), (27, 9)], C["pearl"])
    return g


def gummy_bear() -> Grid:
    g: Grid = {}
    for cells in (ellipse(10.5, 6, 2.5, 2.5), ellipse(21.5, 6, 2.5, 2.5),
                  ellipse(10, 27, 3.5, 3), ellipse(22, 27, 3.5, 3),
                  ellipse(7.5, 18, 2.5, 4), ellipse(24.5, 18, 2.5, 4)):  # fmt: skip
        blob(g, cells, C["lavender"], C["outline"])
    blob(g, ellipse(16, 20, 7.5, 8), C["lavender"], C["outline"])
    blob(g, ellipse(16, 10, 6.5, 5.5), C["lavender"], C["outline"])
    dots(g, [(13, 9), (19, 9), (15, 12), (16, 12), (17, 12)], C["outline"])
    dots(g, [(12, 11), (20, 11)], C["blossom"])
    dots(g, [(12, 6), (13, 6), (12, 7), (12, 17), (12, 18), (13, 16)], C["lilac-light"])
    return g


def dolphin() -> Grid:
    g: Grid = {}
    body: Cells = set()
    for i in range(0, 25):  # an arc of circles: the jump, head (left) thick, tail (right) thin
        t = math.pi * (0.08 + 0.8 * i / 24)
        x, y = 16 - 10 * math.cos(t), 23 - 13 * math.sin(t)
        r = 4.8 - 2.6 * i / 24
        body |= ellipse(x, y, r, r)
    snout = ellipse(4.5, 24.5, 2.6, 1.6)
    fin = polygon([(13, 11), (15, 4), (19, 10)])
    end_x, end_y = 16 - 10 * math.cos(math.pi * 0.88), 23 - 13 * math.sin(math.pi * 0.88)
    tail = polygon([(end_x - 1, end_y), (end_x + 5, end_y - 3), (end_x + 3, end_y + 1),
                    (end_x + 5, end_y + 5), (end_x - 1, end_y + 2)])  # fmt: skip
    shape = body | snout | fin | tail
    blob(g, shape, C["aqua"], C["outline"])
    for x, y in shape:  # pearly belly on the inner side of the arc
        if math.hypot(x + 0.5 - 16, y + 0.5 - 23) < 10.5 and y > 12:
            g[(x, y)] = C["pearl"]
    for x, y in shape:  # shade on the back
        if math.hypot(x + 0.5 - 16, y + 0.5 - 23) > 13.2 and g[(x, y)] == C["aqua"]:
            g[(x, y)] = C["aqua-shade"]
    dots(g, [(6, 20)], C["outline"])  # eye
    dots(g, [(7, 22), (8, 22)], C["blossom"])  # cheek
    for x in range(1, 31):  # water
        if (x, 30) not in g:
            g[(x, 30)] = C["aqua-shade"] if x % 3 else C["sky-blue"]
    return g


def opal_shell() -> Grid:
    g: Grid = {}
    fan = {c for c in ellipse(16, 24, 13, 15) if c[1] <= 24} | rect(13, 25, 19, 27)
    blob(g, fan, C["lavender"], C["outline"])
    stripes = (C["lavender"], C["sky-blue"], C["sakura"])
    for x, y in fan:
        if y <= 24:
            angle = math.atan2(24 - y, x + 0.5 - 16)
            g[(x, y)] = stripes[int(angle / (math.pi / 9)) % 3]
    dots(g, rect(13, 25, 19, 27), C["lilac-light"])
    dots(g, [(10, 14), (11, 13), (17, 12), (22, 15), (21, 16)], C["pearl"])
    dots(g, [(13, 26), (19, 26)], C["outline"])
    return g


def star_jar() -> Grid:
    g: Grid = {}
    blob(g, rect(9, 10, 22, 28), C["night"], C["outline"])
    blob(g, rect(11, 7, 20, 9), C["ice"], C["outline"])
    blob(g, rect(12, 3, 19, 6), C["star"], C["outline"])
    colors = [C["night"], C["night"], C["periwinkle"], C["lavender"], C["cosmos"], C["blossom"]]
    for y in range(10, 29):
        for x in range(9, 23):
            g[(x, y)] = colors[min(len(colors) - 1, (y - 10) // 3)]
    dots(g, [(x, 11) for x in range(10, 22)] + [(10, y) for y in range(12, 27)], C["ice"])
    dots(g, [(14, 13), (19, 15), (16, 18), (12, 20), (20, 21)], C["pollen"])
    dots(g, [(13, 13), (15, 13), (14, 12), (14, 14)], C["star"])
    blob(g, ellipse(14.5, 25, 1.5, 1.5), C["pearl"], None)
    blob(g, ellipse(19, 24, 1.2, 1.2), C["pearl"], None)
    dots(g, [(14, 4), (15, 4)], C["pollen-soft"])
    return g


def crystal_heart() -> Grid:
    g: Grid = {}
    shards = [([(9, 22), (12, 8), (15, 22)], C["crystal-pink"]),
              ([(17, 22), (21, 6), (24, 22)], C["crystal-pink"]),
              ([(13, 23), (16.5, 3), (20, 23)], C["ice"]),
              ([(5, 23), (7, 14), (10, 23)], C["ice"]),
              ([(23, 23), (26, 13), (28, 23)], C["ice"])]  # fmt: skip
    for points, color in shards:
        blob(g, polygon(points), color, C["amethyst"])
    for points, _ in shards:  # a highlight down the middle of each shard
        top = points[1]
        for y in range(int(top[1]) + 3, 20, 2):
            g[(int(top[0]), y)] = C["pearl"]
    blob(g, rect(4, 23, 28, 24), C["lavender"], C["amethyst"])
    for i in range(11):  # pearl necklace
        x = 6 + i * 2
        y = 27 + round(2 * math.sin(math.pi * i / 10))
        g[(x, y)] = C["pearl-pink"]
        g[(x, y - 1)] = C["blossom"] if i % 2 else C["pearl"]
    return g


def photo_frame() -> Grid:
    """Memory decor of spec 3.18: a pink frame with a tiny garden photo, a bow and a stand."""
    g: Grid = {}
    blob(g, polygon([(13, 26), (19, 26), (21, 30), (11, 30)]), C["blossom-line"], C["outline"])
    blob(g, rect(5, 6, 26, 26), C["soft-pink"], C["outline"])
    dots(g, [(x, 7) for x in range(6, 26)] + [(6, y) for y in range(8, 26)], C["blossom"])
    photo = rect(9, 10, 22, 22)
    dots(g, photo, C["sky-blue"])
    dots(g, {c for c in ellipse(13, 24, 9, 6) if c in photo}, C["mint"])  # hill
    dots(g, {c for c in ellipse(22, 25, 7, 5) if c in photo}, C["leaf"])
    blob(g, ellipse(19.5, 13.5, 2, 2), C["glow"], None)  # sun
    dots(g, [(11, 12), (12, 12), (14, 11)], C["pearl"])  # cloud
    for x, y, color in ((12, 18, C["blossom"]), (16, 19, C["lavender"]), (14, 20, C["sakura"])):
        g[(x, y)] = color  # little flowers on the hill
        g[(x, y + 1)] = C["leaf-dark"]
    dots(g, [(x, 9) for x in range(9, 23)] + [(8, y) for y in range(10, 23)], C["blossom-line"])
    blob(g, polygon([(10, 2), (16, 5), (10, 8)]), C["accent"], C["outline-raspberry"])  # bow
    blob(g, polygon([(22, 2), (16, 5), (22, 8)]), C["accent"], C["outline-raspberry"])
    blob(g, ellipse(16, 5, 1.6, 1.6), C["pearl-pink"], None)
    return g


def memory_tree() -> Grid:
    """Memory decor of spec 3.18: a blossom tree with polaroids hanging from its branches."""
    g: Grid = {}
    dots(g, [(x, 30) for x in range(4, 28)], C["leaf"])  # grass
    dots(g, [(x, 31) for x in range(6, 26)], C["leaf-dark"])
    trunk = polygon([(12, 31), (14.5, 26), (15, 17), (17.5, 17), (17.5, 26), (21, 31)])
    trunk |= polygon([(15, 21), (6, 14), (7, 12.5), (16, 19)])  # left branch
    trunk |= polygon([(17, 20), (26, 13), (27, 14.5), (17.5, 22)])  # right branch
    blob(g, trunk, C["mauve"], C["outline"])
    dots(g, [(16, y) for y in range(18, 29)], C["haze"])  # light on the trunk
    clusters = ((9, 10, 4.5, 4), (16, 7, 6, 5), (23, 10, 4.5, 4), (12, 13, 4, 3.5),
                (20, 13, 4, 3.5), (16, 3.5, 3.5, 2.5))  # fmt: skip
    crown: Cells = set()
    for cx, cy, rx, ry in clusters:
        crown |= ellipse(cx, cy, rx, ry)
    blob(g, crown, C["soft-pink"], C["blossom-line"])
    for cx, cy, rx, ry in clusters:  # light upper-left part of every cluster, sakura highlight
        for cell in ellipse(cx - 0.8, cy - 0.8, rx - 1.2, ry - 1.2):
            g[cell] = C["blossom"]
        g[(round(cx - rx / 2), round(cy - ry / 2))] = C["sakura"]
    for x, y in ((5, 16), (25, 17)):  # polaroids on threads from the branch ends
        g[(x + 1, y - 1)] = C["outline"]
        g[(x + 1, y - 2)] = C["outline"]
        blob(g, rect(x, y, x + 3, y + 4), C["pearl"], C["blossom-line"])
        dots(g, [(x + 1, y + 1), (x + 2, y + 1)], C["sky-blue"])
        dots(g, [(x + 1, y + 2), (x + 2, y + 2)], C["mint"])
    for x, y in ((13, 6), (19, 10)):  # two little hearts in the crown
        dots(g, [(x, y), (x + 2, y), (x, y + 1), (x + 1, y + 1), (x + 2, y + 1), (x + 1, y + 2)],
             C["accent"])  # fmt: skip
    dots(g, [(9, 27), (24, 28), (22, 26)], C["blossom"])  # fallen petals
    return g


DECOR = {
    "water-lily": water_lily, "pearl-shell": pearl_shell, "gummy-bear": gummy_bear,
    "dolphin": dolphin, "opal-shell": opal_shell, "star-jar": star_jar,
    "crystal-heart": crystal_heart, "photo-frame": photo_frame, "memory-tree": memory_tree,
}  # fmt: skip
