"""Generated pixel art (spec 6.6/6.7) and copied original icons."""

import re
from pathlib import Path

import pytest

from app.models.garden import FLOWER_CODES, STAGES
from scripts.build_sprites import ICON_COLORS, C

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "app" / "static" / "img"
ALLOWED = {c.upper() for c in list(C.values()) + list(ICON_COLORS.values())}
COLOR_RE = re.compile(r'(?:fill|stroke)="(#[0-9A-Fa-f]{6})"')


def colors(path: Path) -> set[str]:
    return {c.upper() for c in COLOR_RE.findall(path.read_text(encoding="utf-8"))}


@pytest.mark.parametrize("code", FLOWER_CODES)
@pytest.mark.parametrize("stage", STAGES)
def test_flower_stage_sprite_exists(code, stage):
    path = STATIC / "flowers" / code / f"{stage}.svg"
    assert path.exists()
    assert 'viewBox="0 0 32 32"' in path.read_text(encoding="utf-8")


def test_only_v43_flowers():
    dirs = {p.name for p in (STATIC / "flowers").iterdir() if p.is_dir()}
    assert dirs == set(FLOWER_CODES)
    assert "lotus" not in dirs and "lily-dark" not in dirs


def test_sprite_sheet_has_every_symbol():
    sheet = (STATIC / "flowers" / "sprite.svg").read_text(encoding="utf-8")
    for code in FLOWER_CODES:
        for stage in [*STAGES, "head"]:
            assert f'id="flower-{code}-{stage}"' in sheet


def test_bud_and_bloom_are_unique_per_flower():
    for stage in ("bud", "bloom"):
        paths = [STATIC / "flowers" / c / f"{stage}.svg" for c in FLOWER_CODES]
        bodies = {p.read_text(encoding="utf-8") for p in paths}
        assert len(bodies) == len(FLOWER_CODES)


# section icons for EXTRA_NAV, drawn by hand (not by scripts/build_sprites.py): no pure black,
# but they may use colours outside the generator's palette
HAND_DRAWN = {"universities", "terms", "languages", "writing", "bag", "letters"}


def test_generated_art_uses_palette_without_black():
    files = list((STATIC / "flowers").rglob("*.svg")) + list((STATIC / "pixel").glob("*.svg"))
    assert files
    for path in files:
        used = colors(path)
        assert "#000000" not in used, path
        if path.parent.name == "pixel" and path.stem in HAND_DRAWN:
            continue
        assert used <= ALLOWED, (path, used - ALLOWED)


@pytest.mark.parametrize("name", sorted(HAND_DRAWN))
def test_hand_drawn_nav_icons_exist(name):
    assert (STATIC / "pixel" / f"{name}.svg").is_file()


SPRITES = [
    "penguin",
    "gamepad",
    "moon-star",
    "water-lily",
    "pearl-shell",
    "gummy-bear",
    "dolphin",
    "opal-shell",
    "star-jar",
    "crystal-heart",
    "photo-frame",
    "memory-tree",
    "braindump",
    "wishlist",
    "goals",
    "valley",
    "favicon",
]


@pytest.mark.parametrize("name", SPRITES)
def test_pixel_sprites_exist(name):
    assert (STATIC / "pixel" / f"{name}.svg").exists()


def test_cursors_are_png():
    for name in ("cursor.png", "cursor-pointer.png"):
        assert (STATIC / "pixel" / name).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_original_icons_kept():
    """The old frontend is removed; its 45 pixel icons and 3 hearts live only in app/static."""
    assert len(list((STATIC / "pixel-icons").glob("*.svg"))) == 45
    assert len(list((STATIC / "hearts").glob("*.svg"))) == 3


VALLEY_TERRITORIES = [
    "first-arrival", "whispering-garden", "moonlit-observatory", "starlight-bridge",
    "hidden-sanctuary",
]  # fmt: skip
VALLEY_OBJECTS = [
    "star-firefly", "cloud-whale", "moon-owl", "lantern", "star-bell", "telescope",
    "glow-flower", "secret-star",
]  # fmt: skip


@pytest.mark.parametrize("code", VALLEY_TERRITORIES)
def test_valley_backgrounds_exist(code):
    svg = (STATIC / "valley" / code / "background.svg").read_text(encoding="utf-8")
    assert "<svg" in svg and "#000" not in svg.lower()  # no black in the valley (spec 6.7)


def test_valley_sprite_has_every_object():
    sprite = (STATIC / "valley" / "sprite.svg").read_text(encoding="utf-8")
    for code in VALLEY_OBJECTS:
        assert f'id="valley-{code}"' in sprite
        assert (STATIC / "valley" / "objects" / f"{code}.svg").exists()


def test_filled_checkbox_heart_is_bright_accent():
    """Spec 6.3: the checked heart is filled with --accent (#FF0080), not --accent-dark."""
    css = (ROOT / "app" / "static" / "css" / "bloom.css").read_text(encoding="utf-8")
    assert ".pixel-check .fill { fill: var(--accent); }" in css
    assert ".heart-check .fill { fill: var(--accent); }" in css
    assert "--accent:      #FF0080;" in css
    assert ".heart-check.pulse svg { animation: pulse" in css
    assert ".task.done .task-body { opacity: .5; }" in css


APP = ROOT / "app"


def test_captions_are_readable():
    """Spec 6.8: captions ≥ 14 px in --text-3; --muted stays for placeholders and ✕ only."""
    css = (APP / "static" / "css" / "bloom.css").read_text(encoding="utf-8")
    assert ".small { font-size: .875rem; }" in css
    assert ".muted { color: var(--text-3); }" in css
    sizes = re.findall(r"font-size:\s*\.(\d+)rem", css)
    allowed_tiny = {"62", "78", "72"}  # calendar heart dots (glyphs), bell count badge
    assert {s for s in sizes if float(f"0.{s}") < 0.875} <= allowed_tiny


def test_decorative_icons_are_hidden_and_priority_is_an_image():
    """Spec 6.6: decorative pictures aria-hidden; priority is one role="img" with a label."""
    macro = (APP / "templates" / "macros" / "pixel.html").read_text(encoding="utf-8")
    assert macro.count('{% if not label %} aria-hidden="true"{% endif %}') == 3
    ui = (APP / "static" / "js" / "ui.js").read_text(encoding="utf-8")
    assert "'aria-hidden': label ? null : 'true'" in ui
    assert "role: 'img', 'aria-label': label }" in ui


def test_reduced_motion_turns_animations_off():
    css = (APP / "static" / "css" / "bloom.css").read_text(encoding="utf-8")
    assert re.search(
        r"prefers-reduced-motion: reduce\)\s*\{\s*\*, \*::before, \*::after \{ animation: none "
        r"!important; transition: none !important; \}",
        css,
    )
    js = "".join(p.read_text(encoding="utf-8") for p in (APP / "static" / "js").glob("*.js"))
    assert "behavior: 'smooth'" not in js  # smooth scrolling goes through scrollBehavior()
