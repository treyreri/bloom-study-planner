"""Generated pixel art (spec 6.6/6.7) and copied original icons."""

import re
from pathlib import Path

import pytest

from app.models.garden import FLOWER_CODES, STAGES
from scripts.build_sprites import ICON_COLORS, C

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "app" / "static" / "img"
ORIGINAL = ROOT / "frontend" / "src" / "img" / "pixel-icons"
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


def test_generated_art_uses_palette_without_black():
    files = list((STATIC / "flowers").rglob("*.svg")) + list((STATIC / "pixel").glob("*.svg"))
    assert files
    for path in files:
        used = colors(path)
        assert "#000000" not in used, path
        assert used <= ALLOWED, (path, used - ALLOWED)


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


@pytest.mark.skipif(not ORIGINAL.exists(), reason="old frontend not present")
def test_original_icons_copied_unchanged():
    originals = sorted(ORIGINAL.glob("*.svg"))
    assert originals
    for src in originals:
        copy = STATIC / "pixel-icons" / src.name
        assert copy.read_bytes() == src.read_bytes(), src.name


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
