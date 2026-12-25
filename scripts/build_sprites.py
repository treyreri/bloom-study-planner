"""
Generate Mooni's pixel art (spec §6.4–6.6) from ASCII pixel maps.

    python -m scripts.build_sprites

Writes into app/static/img/:
- flowers/<code>/{sprout,stem,bud,bloom}.svg  32×32 growth stages (pot, sprout and stem shared;
  bud and bouquet unique per flower) and flowers/sprite.svg with <symbol id="flower-<code>-<stage>">
  plus <symbol id="flower-<code>-head"> (flower head only, for priority badges);
- pixel/<code>.svg and pixel/sprite.svg with <symbol id="pixel-<code>"> (penguin, gamepad, … and
  new section icons), pixel/cursor.png, pixel/cursor-pointer.png, pixel/favicon.svg;
- pixel-icons/ and hearts/: the original icons of the old frontend, copied unchanged.

Only palette colours from spec §6.3 are used; there is no black (tests check it).
"""

import shutil
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC_IMG = ROOT / "app" / "static" / "img"
OLD_IMG = ROOT / "frontend" / "src" / "img"

# --- palette (spec §6.3 / §6.7) ----------------------------------------------------
C = {
    "accent": "#FF0080", "accent-dark": "#A8002E", "soft-pink": "#F48FA0",
    "leaf": "#7DBA7F", "leaf-dark": "#4E8A3E", "pollen": "#F6C33B", "outline": "#6B2D5C",
    "outline-raspberry": "#C2185B", "sakura": "#FCD3DE", "sakura-line": "#E68FAE",
    "blossom": "#F9B8CC", "blossom-line": "#E07FA3", "lily": "#FFE3EA", "lily-line": "#EBA0B8",
    "pollen-soft": "#F8D57E", "lavender": "#C9B3F2", "lilac-light": "#EBDDFB", "mint": "#9FE8D4",
    "pearl": "#FBF4F8", "star": "#FFC97A", "cosmos": "#C979E0", "cosmos-dark": "#A24FC4",
    "petal-shade": "#E9DDEE", "mauve": "#B08AB0", "stem": "#6F9E5A", "bud-green": "#9CC46A",
    "gerbera-core": "#B7C76A", "aqua": "#D4F4F6", "aqua-shade": "#A8DDF0",
    "periwinkle": "#8A7FD6", "night": "#7B6BD9", "sky-blue": "#9CCBF0", "amethyst": "#8A4FD8",
    "crystal-pink": "#E9B8F5", "ice": "#E6FAFB", "pearl-pink": "#FF5FA8",
    # Starlight Valley (§6.7): dusty plum-lavender sky, never darker than --outline
    "sky-deep": "#6E5878", "sky-mid": "#846F95", "sky": "#9D8AAE", "sky-mist": "#B9A8C9",
    "sky-glow": "#F4DCE8", "haze": "#D2BFDC", "glow": "#FFF1B8", "waterfall": "#CDEFF5",
}  # fmt: skip
PALETTE = set(C.values())

Grid = dict[tuple[int, int], str]  # (x, y) -> colour


def paint(grid: Grid, art: str, x0: int, y0: int, colors: dict[str, str]) -> None:
    """Draw an ASCII map; '.' and space are transparent, other chars are looked up in colors."""
    for y, row in enumerate(art.strip("\n").splitlines()):
        for x, ch in enumerate(row):
            if ch not in ". " and ch in colors:
                grid[(x0 + x, y0 + y)] = colors[ch]


def to_svg(grid: Grid, size: int, symbol_id: str | None = None, view: str | None = None) -> str:
    """Pixels as <rect>s with crisp edges; one <path> per colour keeps files small."""
    by_color: dict[str, list[str]] = {}
    for (x, y), color in sorted(grid.items(), key=lambda item: (item[0][1], item[0][0])):
        by_color.setdefault(color, []).append(f"M{x} {y}h1v1h-1z")
    paths = "".join(f'<path fill="{c}" d="{"".join(d)}"/>' for c, d in by_color.items())
    view = view or f"0 0 {size} {size}"
    if symbol_id:
        return f'<symbol id="{symbol_id}" viewBox="{view}">{paths}</symbol>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}" '
        f'shape-rendering="crispEdges">{paths}</svg>\n'
    )


# --- flowers -----------------------------------------------------------------------
# Head maps are 9×9. O outline, P petal, H highlight, S shade/second colour, C centre,
# D dark accent, X third colour, d centre dots.
HEADS = {
    "sakura": """
..OO.OO..
.OPPOPPO.
.OPHPHPO.
OOPPCPPOO
OPPCCCPPO
OOPPCPPOO
.OPPOPPO.
.OPO.OPO.
..O...O..""",
    "blossom": """
..OOOOO..
.OPPHPPO.
OPHPOPPPO
OPPOCOPPO
OOOCCCOOO
OPPOCOPPO
OPPPOPPSO
.OPPPPSO.
..OOOOO..""",
    "lily-pink": """
....O....
.O.OPO.O.
.OPOHOPO.
..OPSPO..
OPPPCPPPO
..OPCPO..
.OPOSOPO.
.O.OPO.O.
....O....""",
    "orchid": """
.OOO.OOO.
OPPHOHPPO
OPPPOPPPO
.OPPCPPO.
OOOCCCOOO
OPPPCPPPO
OPHPOPHPO
.OOO.OOO.
.........""",
    "hydrangea": """
..OOOOO..
.OPPOXXO.
OPCPOXCXO
OSSOPPOXO
OSCSPCPOO
OSSOPPOXO
.OXXOSSO.
.OXCOSCO.
..OOOOO..""",
    "cosmos": """
.O.OOO.O.
OPOPDPOPO
.OPPDPPO.
OPPCdCPPO
ODDdCdDDO
OPPCdCPPO
.OPPDPPO.
OPOPDPOPO
.O.OOO.O.""",
    "eustoma": """
.OO.O.OO.
OPPOPOPPO
OPHPPPSPO
OPHPPPSPO
.OPPPPSO.
.OPPCPSO.
..OPPSO..
...OOO...
.........""",
    "gerbera": """
..O.O.O..
.OPOPOPO.
OPPSPSPPO
.OSCCCSO.
OPSCdCSPO
.OSCCCSO.
OPPSPSPPO
.OPOPOPO.
..O.O.O..""",
}

FLOWER_COLORS = {
    "sakura": {"O": C["sakura-line"], "P": C["sakura"], "H": C["pearl"], "S": C["sakura-line"],
               "C": C["pollen-soft"]},
    "blossom": {"O": C["blossom-line"], "P": C["blossom"], "H": C["pearl"], "S": C["sakura"],
                "C": C["pollen"]},
    "lily-pink": {"O": C["lily-line"], "P": C["lily"], "H": C["pearl"], "S": C["lily-line"],
                  "C": C["gerbera-core"]},
    "orchid": {"O": C["outline"], "P": C["lavender"], "H": C["lilac-light"],
               "S": C["lilac-light"], "C": C["pearl-pink"]},
    "hydrangea": {"O": C["mauve"], "P": C["blossom"], "X": C["lavender"], "S": C["sky-blue"],
                  "C": C["pollen-soft"], "H": C["pearl"]},
    "cosmos": {"O": C["outline"], "P": C["cosmos"], "D": C["cosmos-dark"], "C": C["pollen"],
               "d": C["star"], "H": C["lilac-light"], "S": C["cosmos-dark"]},
    "eustoma": {"O": C["mauve"], "P": C["pearl"], "H": C["lilac-light"], "S": C["petal-shade"],
                "C": C["lavender"]},
    "gerbera": {"O": C["mauve"], "P": C["pearl"], "S": C["petal-shade"], "C": C["gerbera-core"],
                "d": C["pollen"], "H": C["lilac-light"]},
}  # fmt: skip

# the unique detail drawn on each flower's bud (8×9, D = detail colour)
BUD_DETAIL = {
    "sakura": ("....D...\n" * 2, C["sakura-line"]),
    "blossom": ("", C["blossom-line"]),
    "lily-pink": ("\n\n...D....\n.....D..\n..D.....\n....D...", C["lily-line"]),
    "orchid": ("...DD...", C["pearl-pink"]),
    "hydrangea": ("\n\n..D..D..\n....D...\n..D...D.\n...D.D..", C["sky-blue"]),
    "cosmos": ("\n\n....D...\n....D...\n....D...\n....D...\n....D...", C["cosmos-dark"]),
    "eustoma": ("\n\n\n.....D..\n....D...\n...D....", C["petal-shade"]),
    "gerbera": ("\n\n\n\n..DDDD..", C["gerbera-core"]),
}

BUD = """
...OO...
..OPPO..
.OPHPPO.
.OPHPPO.
OPPPPPPO
OPPPPPPO
OPPPPPSO
.OPPPSO.
..OOOO.."""

POT = """
.RRRRRRRRRRRRRR.
RRRRRRRRRRRRRRRR
.RBHHBBBBBBBBBR.
.RBHBBBBBBBBBBR.
..RBHBBBBBBBBR..
..RBBBBBBBBBBR..
..RBBBBBBBBBBR..
...RBBBBBBBBR...
...RBBBBBBBBR...
....RRRRRRRR...."""
POT_COLORS = {"R": C["blossom-line"], "B": C["soft-pink"], "H": C["sakura"]}

LEAF_RIGHT = """
.LLL.
LLLLL
LLLLD
.DDD."""
LEAF_LEFT = """
.LLL.
LLLLL
DLLLL
.DDD."""
LEAF_COLORS = {"L": C["leaf"], "D": C["leaf-dark"]}
STEM_COLORS = {"s": C["stem"], "k": C["leaf-dark"]}


def stem(grid: Grid, top: int, bottom: int, x: int = 15) -> None:
    for y in range(top, bottom + 1):
        grid[(x, y)] = C["stem"]
        grid[(x + 1, y)] = C["leaf-dark"]


def pot(grid: Grid) -> None:
    paint(grid, POT, 8, 22, POT_COLORS)


def sprout() -> Grid:
    grid: Grid = {}
    stem(grid, 15, 21)
    paint(grid, LEAF_LEFT, 10, 14, LEAF_COLORS)
    paint(grid, LEAF_RIGHT, 17, 12, LEAF_COLORS)
    pot(grid)
    return grid


def stem_stage() -> Grid:
    grid: Grid = {}
    stem(grid, 4, 21)
    paint(grid, LEAF_RIGHT, 17, 16, LEAF_COLORS)
    paint(grid, LEAF_LEFT, 10, 11, LEAF_COLORS)
    paint(grid, LEAF_RIGHT, 17, 6, LEAF_COLORS)
    grid[(15, 3)] = C["leaf"]
    grid[(16, 3)] = C["leaf"]
    pot(grid)
    return grid


def bud(code: str) -> Grid:
    grid: Grid = {}
    colors = FLOWER_COLORS[code]
    stem(grid, 12, 21)
    paint(grid, LEAF_LEFT, 10, 16, LEAF_COLORS)
    paint(grid, LEAF_RIGHT, 17, 14, LEAF_COLORS)
    paint(grid, BUD, 12, 2, colors)
    detail, detail_color = BUD_DETAIL[code]
    detail_grid: Grid = {}
    paint(detail_grid, detail or ".", 12, 2, {"D": detail_color})
    for key, value in detail_grid.items():
        if grid.get(key) in (colors["P"], colors.get("H"), colors.get("S")):
            grid[key] = value
    # two sepals hugging the bottom of the bud
    for x, y in ((12, 10), (13, 11), (14, 11), (19, 10), (18, 11), (17, 11)):
        grid[(x, y)] = C["leaf"]
    pot(grid)
    return grid


BOW = """
.AA....AA.
AaAA..AAaA
AAAAkkAAAA
.AA.kk.AA.
...A..A...
..A....A..
"""


def bloom(code: str) -> Grid:
    """Bouquet without a pot: three heads (the centre one higher), stems meet at a pink bow."""
    grid: Grid = {}
    colors = FLOWER_COLORS[code]
    # stems: from each head down to the bow at (15–16, 22)
    for y in range(11, 23):
        grid[(15, y)] = C["stem"]
        grid[(16, y)] = C["leaf-dark"]
    for i, y in enumerate(range(16, 23)):
        grid[(7 + i, y)] = C["stem"]
        grid[(24 - i, y)] = C["stem"]
    for y in range(23, 30):
        grid[(13 + (y - 23) // 4, y)] = C["stem"]
        grid[(15, y)] = C["stem"]
        grid[(16, y)] = C["leaf-dark"]
        grid[(18 - (y - 23) // 4, y)] = C["stem"]
    paint(grid, LEAF_LEFT, 2, 18, LEAF_COLORS)
    paint(grid, LEAF_RIGHT, 25, 18, LEAF_COLORS)
    paint(grid, HEADS[code], 2, 8, colors)
    paint(grid, HEADS[code], 21, 8, colors)
    paint(grid, HEADS[code], 11, 2, colors)
    paint(grid, BOW, 11, 21, {"A": C["accent"], "a": C["pearl-pink"], "k": C["outline-raspberry"]})
    return grid


def head(code: str) -> Grid:
    grid: Grid = {}
    paint(grid, HEADS[code], 0, 0, FLOWER_COLORS[code])
    return grid


# --- new pixel elements (spec §6.5) and section icons without an original -------------
PENGUIN = """
...........oooooooo.............
.........oooooooooooo...........
........ooooooooooooooaa........
.......oooooooooooooooaAa.......
......ooooooooooooooooooa.......
......ooowwwwwooowwwwwoo........
.....ooowwwwwwwwwwwwwwwoo.......
.....oowwwPwwwwwwwPwwwwoo.......
.....oowwwPwwwwwwwPwwwwoo.......
.....oowwwwwwyyywwwwwwwoo.......
.....oowwkkwwyyywwwkkwwoo.......
.....ooowwwwwwwwwwwwwwooo.......
....oooowwwwwwwwwwwwwwoooo......
...oooooowwwwwwwwwwwwoooooo.....
..ooo.ooowwwwwwwwwwwwooo.ooo....
..oo..ooowwwwwwwwwwwwooo..oo....
..o...ooowwwwwwwwwwwwooo...o....
......ooowwwwwwwwwwwwooo........
......oooowwwwwwwwwwoooo........
.......ooowwwwwwwwwwooo.........
........oooowwwwwwoooo..........
.........oooooooooooo...........
.........yyyy....yyyy...........
........yyyyy....yyyyy..........
"""
PENGUIN_COLORS = {"o": C["outline"], "w": C["pearl"], "P": C["outline"], "y": C["pollen"],
                  "k": C["blossom"], "a": C["accent"], "A": C["pearl-pink"]}  # fmt: skip

GAMEPAD = """
................................
................................
................................
................................
................................
................................
................................
.......oooooooooooooooooo.......
.....oobbbbbbbbbbbbbbbbbboo.....
....obbbbbbbbbbbbbbbbbbbbbbo....
...obbbbbbbbbbbbbbbbbbbbbbbbo...
...obbbddbbbbbbbbbbbbbbmmbbbo...
..obbbbddbbbbbbbbbbbbbbmmbbbbo..
..obbddddddbbbbbbbbbllbbbbmmbo..
..obbddddddbbbbsbbbbllbbbbmmbo..
..obbbbddbbbbbbbbbbbbbbllbbbbo..
..obbbbddbbbbbbbbbbbbbbllbbbbo..
..obbbbbbbbbbboooobbbbbbbbbbbo..
..obbbbbbbbbbo....obbbbbbbbbbo..
...obbbbbbbbo......obbbbbbbbo...
....obbbbbbo........obbbbbbo....
.....oooooo..........oooooo.....
"""
GAMEPAD_COLORS = {"o": C["outline-raspberry"], "b": C["blossom"], "d": C["lavender"],
                  "m": C["mint"], "l": C["lavender"], "s": C["pollen"]}  # fmt: skip

# Moon-star (§6.5): lavender crescent with a white wing, a warm yellow star, yellow curls
MOON_STAR = """
................................
................................
..........ooooo.................
........oovvvvoo................
.......ovvvvvvo.........o.......
......ovvvvvoo.........oyo......
.....ovvvvvo.........ooyyyoo....
.....ovvvvo..........oyyyyyo....
....ovvvvvo...........oyyyo.....
....ovvvvo...........oyyoyyo....
....ovvvvo...........oo...oo....
...ovvvvvo.......................
...ovvvvvo.....oooo..............
...ovvvvvo...oowwwwoo............
...ovvvvvo..owwwwwwwwo...........
...ovvvvvvoowwwwwllwwo...........
...ovvvvvvvowwwwlllwo............
....ovvvvvvvowwllllo.............
....ovvvvvvvvoowwoo..............
....oovvvvvvvvvoo.......s........
.....oovvvvvvvvvvoo....s.s.......
......oolvvvvvvvvvvoooo...s......
.......oollvvvvvvvvvvvo..........
.........oollvvvvvvvoo...........
...........oooooooooo....s.......
.....s..................s.s......
....s.s..................s.......
.....s..s........................
........s.s......................
.........s.......................
................................
................................
"""
MOON_STAR_COLORS = {"o": C["outline"], "v": C["lavender"], "l": C["lilac-light"],
                    "w": C["pearl"], "y": C["star"], "s": C["pollen"]}  # fmt: skip

# 24×24 icons for sections without an original icon, in the style of the original set:
# raspberry outline, pastel fills, a small heart detail.
ICON_COLORS = {"o": "#A83361", "w": "#FFF8F2", "p": "#FF9EBB", "l": "#FFD6DF", "y": "#FFE49B",
               "g": "#77A96B", "v": "#CDB4F5", "h": "#E66290", "b": "#A6DEEA"}  # fmt: skip
ORIGINAL_ICON_COLORS = set(ICON_COLORS.values())

ICONS = {
    # Brain Dump: a thought cloud with a heart
    "braindump": """
........................
........................
.......oooo..oooo.......
......owwwwoowwwwo......
....oowwwwwwwwwwwwoo....
...owwwwwwwwwwwwwwwwo...
..owwwwwhhwwhhwwwwwwwo..
..owwwwhpphhpphwwwwwwo..
..owwwwhpppppphwwwwwwo..
...owwwwhpppphwwwwwwo...
...owwwwwhpphwwwwwwwo...
..owwwwwwwhhwwwwwwwwwo..
..owwwwwwwwwwwwwwwwwwo..
...oowwwwwwwwwwwwwwoo...
.....oooowwwwwwoooo.....
.........oooooo.........
.......ooo..............
......owwo..............
......oooo..............
...ooo..................
...owo..................
...ooo..................
........................
........................""",
    # Wishlist: a star with a heart
    "wishlist": """
........................
...........oo...........
..........oyyo..........
..........oyyo..........
.........oyyyyo.........
.........oyyyyo.........
.oooooooooyyyyoooooooo..
.oyyyyyyyyyyyyyyyyyyyo..
..oyyyyyyhhyyhhyyyyyo...
...oyyyyhpphhpphyyyo....
....oyyyhpppppphyyo.....
.....oyyyhpppphyyo......
.....oyyyyhpphyyyo......
....oyyyyyyhhyyyyyo.....
....oyyyyyyyyyyyyyo.....
...oyyyyyoooooyyyyyo....
...oyyyyo.....oyyyyo....
..oyyyoo.......ooyyyo...
..oyyo...........oyyo...
..ooo.............ooo...
........................
........................
........................
........................""",
    # Goals: a flag on a hill with a heart
    "goals": """
........................
.....oo.................
.....ooooooooo..........
.....oohhpphhpoo........
.....ophpppphppo........
.....oppphhpppppo.......
.....opppphppppo........
.....oohhpphhpoo........
.....ooooooooo..........
.....oo.................
.....oo.................
.....oo.................
.....oo.................
.....oo.................
.....oo.................
....oooo................
...oggggoooooo..........
..ogggggggggggoo........
.oggggggggggggggoo......
oggggggggggggggggggoooo.
ogggggggggggggggggggggo.
oooooooooooooooooooooooo
........................
........................""",
    # Starlight Valley: a crescent and stars over a floating island
    "valley": """
........................
..........ooo.......o...
.........ovvo......oyo..
........ovvo........o...
........ovo.............
.......ovvo.....o.......
.......ovvo....oyo......
.......ovvvo....o.......
........ovvvoo..........
........ovvvvvo.........
.........oovvvo....o....
...........ooo....oyo...
...................o....
.....oooooooooooooo.....
....owwwwwwwwwwwwwwo....
...oggggggggggggggggo...
...ogghhggggggggggggo...
....oghppggggggggggo....
.....oghhggggggggo......
......oooggggggoo.......
.........oooooo.........
...........bb...........
...........bb...........
........................""",
}

ARROW = """
O...........
OO..........
OPO.........
OPPO........
OPPPO.......
OPPPPO......
OQQQQQO.....
OQQQQQQO....
OQQQQQQQO...
OQQQQQQQQO..
ORRRRRRRRRO.
ORRRRROOOOOO
ORROPRO.....
ORO.OPPO....
OO..OPPO....
O....OPPO...
.....OPPO...
......OO...."""
ARROW_COLORS = {"O": C["outline"], "P": C["sakura"], "Q": C["lilac-light"], "R": C["aqua"]}
HEART = """
.KK...KK.
KAAK.KAAK
KAaAKAAAK
KAAAAAAAK
.KAAAAAK.
..KAAAK..
...KAK...
....K...."""
HEART_COLORS = {"K": C["outline-raspberry"], "A": C["accent"], "a": C["pearl"]}


def png(grid: Grid, size: int) -> bytes:
    """A minimal RGBA PNG writer (no Pillow needed)."""
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            color = grid.get((x, y))
            if color is None:
                row += b"\0\0\0\0"
            else:
                row += bytes.fromhex(color[1:]) + b"\xff"
        rows.append(bytes(row))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
        + chunk(b"IEND", b"")
    )


STAGE_BUILDERS = {"sprout": lambda code: sprout(), "stem": lambda code: stem_stage(),
                  "bud": bud, "bloom": bloom}  # fmt: skip


def build() -> None:
    flowers_dir = STATIC_IMG / "flowers"
    pixel_dir = STATIC_IMG / "pixel"
    pixel_dir.mkdir(parents=True, exist_ok=True)

    symbols = []
    for code in HEADS:
        (flowers_dir / code).mkdir(parents=True, exist_ok=True)
        for stage, builder in STAGE_BUILDERS.items():
            grid = builder(code)
            (flowers_dir / code / f"{stage}.svg").write_text(to_svg(grid, 32), encoding="utf-8")
            symbols.append(to_svg(grid, 32, f"flower-{code}-{stage}"))
        # head padded to 12×12 so it stays crisp at 24 px (2 px per pixel)
        symbols.append(to_svg(head(code), 12, f"flower-{code}-head", view="-1 -1 11 11"))
    (flowers_dir / "sprite.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" style="display:none" aria-hidden="true">'
        + "".join(symbols) + "</svg>\n", encoding="utf-8",
    )  # fmt: skip

    elements = {
        "penguin": (PENGUIN, PENGUIN_COLORS, 32),
        "gamepad": (GAMEPAD, GAMEPAD_COLORS, 32),
        "moon-star": (MOON_STAR, MOON_STAR_COLORS, 32),
    }
    elements |= {name: (art, ICON_COLORS, 24) for name, art in ICONS.items()}
    pixel_symbols = []
    grids: dict[str, tuple[Grid, int]] = {}
    for name, (art, colors, size) in elements.items():
        grid: Grid = {}
        paint(grid, art, 0, 0, colors)
        grids[name] = (grid, size)
    from scripts.decor_sprites import DECOR  # shapes-based decor of spec 6.5

    grids |= {name: (draw(), 32) for name, draw in DECOR.items()}
    for name, (grid, size) in grids.items():
        (pixel_dir / f"{name}.svg").write_text(to_svg(grid, size), encoding="utf-8")
        pixel_symbols.append(to_svg(grid, size, f"pixel-{name}"))
    (pixel_dir / "sprite.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" style="display:none" aria-hidden="true">'
        + "".join(pixel_symbols) + "</svg>\n", encoding="utf-8",
    )  # fmt: skip

    cursor: Grid = {}
    paint(cursor, ARROW, 2, 2, ARROW_COLORS)  # hotspot 2 2 (spec §6.6)
    (pixel_dir / "cursor.png").write_bytes(png(cursor, 32))
    paint(cursor, HEART, 18, 19, HEART_COLORS)
    (pixel_dir / "cursor-pointer.png").write_bytes(png(cursor, 32))

    from scripts.valley_sprites import build_valley

    build_valley(STATIC_IMG / "valley", to_svg)

    favicon = head("sakura")
    (pixel_dir / "favicon.svg").write_text(to_svg(favicon, 9, view="-1 -1 11 11"), encoding="utf-8")

    # the original icons of the old frontend, unchanged (user decision)
    for folder in ("pixel-icons", "hearts"):
        target = STATIC_IMG / folder
        target.mkdir(parents=True, exist_ok=True)
        for source in sorted((OLD_IMG / folder).glob("*.svg")):
            shutil.copyfile(source, target / source.name)


if __name__ == "__main__":
    build()
    print("Спрайты собраны в app/static/img/")
