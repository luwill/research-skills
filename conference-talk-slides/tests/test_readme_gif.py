"""Verify the GIFs without installing any of the illustrator's fonts."""

import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / "examples/conference"
sys.path.insert(0, str(EX))
from animate_swaps import Canvas, evidence, filename, timeline
from demo import replay


@pytest.fixture(scope="module")
def audit(tmp_path_factory):
    return evidence(replay(tmp_path_factory.mktemp("gif-proof")))


@pytest.mark.parametrize("locale", ["en", "zh"])
def test_homepage_embeds_local_gif_and_static_alternatives(locale):
    doc = "README.md" if locale == "en" else "README.zh-CN.md"
    sections = (ROOT / doc).read_text(encoding="utf-8").split("\n## ")[1:]
    (slides,) = (section for section in sections if "examples/conference/demo.py" in section)
    base = f"examples/conference/swaps-{locale}"
    assert f'<img src="{base}.gif" alt="' in slides
    assert f'srcset="{base}-mobile.gif"' in slides
    for suffix in ("", "-mobile"):
        path = f"{base}{suffix}.svg"
        assert f'srcset="{path}"' in slides and (ROOT / path).is_file()
    assert f"]({base}.svg)" in slides
    assert slides.index("prefers-reduced-motion") < slides.index("-mobile.gif")
    assert slides.index(f"{base}.gif") < slides.index("examples/conference/demo.py")


def digits(frame, x, y):
    # Ignore hue and isolate the numeral strokes from the light cell background.
    box = (x - 72, y - 20, x + 72, y + 20)
    crop = frame.crop(box).convert("L")
    return crop.point(lambda luma: 255 if luma < 145 else 0)


def distance(a, b):
    return ImageChops.difference(a, b).histogram()[255]


@pytest.mark.parametrize("locale", ["en", "zh"])
@pytest.mark.parametrize("mobile", [False, True])
def test_gif_matches_real_audit_and_exchanges_only_the_pptx_values(audit, locale, mobile):
    asset = EX / filename(locale, mobile)
    spec = Canvas(audit, {}, locale, mobile)
    steps = list(timeline())
    snapshots = {}
    assert asset.stat().st_size < 1024 * 1024
    with Image.open(asset) as gif:
        assert gif.format == "GIF" and gif.info["loop"] == 0
        assert (gif.width, gif.height) == (spec.width, spec.height)
        assert json.loads(gif.info["comment"]) == audit
        assert gif.n_frames == len(steps)
        source = (0, 99, spec.source + 73, spec.footer)
        stable = gif.crop(source).convert("RGB").tobytes()
        for i, (stage, progress, hold) in enumerate(steps):
            gif.seek(i)
            gif.load()
            assert gif.info["duration"] == hold
            assert gif.crop(source).convert("RGB").tobytes() == stable
            if stage in {"original", "result", "restored"} or (
                stage in {"mnli", "dice"} and progress == 1
            ):
                rgb = gif.convert("RGB")
                if stage in snapshots:  # the poster must show the actual detection result
                    assert ImageChops.difference(rgb, snapshots[stage]).getbbox() is None
                snapshots[stage] = rgb
    assert steps[0][0] == "result" and steps[-1][0] == "restored"
    for group, top in enumerate(spec.top):
        original = [digits(snapshots["original"], spec.copy, y) for y in (top, top + spec.dy)]
        assert distance(*original) > 100
        for phase in ("mnli", "dice", "result", "restored"):
            swapped = phase in {"dice", "result"} or (phase == "mnli" and group == 0)
            for row in (0, 1):
                ink = digits(snapshots[phase], spec.copy, top + row * spec.dy)
                expected = row ^ int(swapped)
                assert distance(ink, original[expected]) * 2 < distance(ink, original[1 - expected])
