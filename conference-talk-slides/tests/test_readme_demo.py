"""The repository home pages show the live audit, including the two deliberate faults."""

import hashlib
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as XML
from zipfile import ZipFile

from pptx import Presentation

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / "examples/conference"
SLIDES = ROOT / "conference-talk-slides/scripts"
DECK = EX / "talk.pptx"


def cli(directory, script, *args, expected=0):
    proc = subprocess.run(
        [sys.executable, "-B", "-S", script, *args],
        cwd=directory,
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == expected, proc.stderr
    return proc.stdout


def test_readme_output_replays_from_outside_the_worktree(tmp_path):
    actual = cli(tmp_path, EX / "demo.py")
    assert not list(tmp_path.iterdir())
    for file, locale in (("README.md", "en"), ("README.zh-CN.md", "zh")):
        readme = (ROOT / file).read_text(encoding="utf-8")
        paper, slides = readme.split("\n## ", 3)[1:3]
        assert "python3 -B -S examples/paper-cycle/demo.py" in paper
        assert f"examples/paper-cycle/weights-{locale}.svg" in paper
        assert "python3 -B -S examples/conference/demo.py" in slides
        assert f"examples/conference/swaps-{locale}.svg" in slides
        assert f"```text\n{actual}```" in slides
        assert "examples/conference/talk.pptx" in slides
    cli(tmp_path, EX / "draw_swaps.py")
    for svg in EX.glob("swaps-*.svg"):
        doc = XML.parse(svg)
        assert not any(e.tag.endswith(("script", "image", "foreignObject")) for e in doc.iter())
        assert not any(k.endswith("href") for e in doc.iter() for k in e.attrib)


def test_demo_only_changes_four_table_cells_and_refuses_overwrite(tmp_path):
    ref = hashlib.sha256(DECK.read_bytes()).hexdigest()
    dest = tmp_path / "示例 #1"
    cli(tmp_path, EX / "demo.py", "--out", dest)
    names = {
        "original.html",
        "swapped.html",
        "restored.html",
        "swapped-for-demo.pptx",
        "restored.pptx",
    }
    assert {p.name for p in dest.iterdir()} == names
    before = {k: (dest / k).read_bytes() for k in names}
    cli(tmp_path, EX / "demo.py", "--out", dest, expected=2)
    assert before == {k: (dest / k).read_bytes() for k in names}
    assert hashlib.sha256(DECK.read_bytes()).hexdigest() == ref
    with (
        ZipFile(DECK) as a,
        ZipFile(dest / "swapped-for-demo.pptx") as b,
        ZipFile(dest / "restored.pptx") as c,
    ):
        assert a.namelist() == b.namelist() == c.namelist()
        assert all(a.read(k) == c.read(k) for k in a.namelist())
        changed = [k for k in a.namelist() if a.read(k) != b.read(k)]
        assert len(changed) == 2 and all(
            re.fullmatch(r"ppt/slides/slide\d+\.xml", k) for k in changed
        )
        for name in changed:
            left, right = [XML.fromstring(x.read(name)).findall(".//{*}tbl//{*}t") for x in (a, b)]
            assert (
                len(left) == len(right) and sum(l.text != r.text for l, r in zip(left, right)) == 2
            )
    report = before["swapped.html"].decode()
    for slide, cell in [(3, "E2"), (3, "E3"), (6, "D7"), (6, "D9")]:
        assert f'href="#s{slide}-t1-{cell}"' in report
    assert report.count('class="trace mismatch"') == 4


def test_shipped_deck_matches_brief_and_credits():
    cmd = [
        sys.executable,
        "-B",
        SLIDES / "proof.py",
        DECK,
        "--brief",
        EX / "talk.json",
        "--source-map",
        EX / "sources.json",
        "--audit-only",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    deck = Presentation(DECK)
    assert len(deck.slides) == 7
    for slide, link in [
        (2, "proceedings.mlr.press/v235/hayou24a.html"),
        (5, "doi.org/10.1038/s41467-024-44824-z"),
    ]:
        notes = deck.slides[slide - 1].notes_slide.notes_text_frame.text
        assert (
            link in notes and "creativecommons.org/licenses/by/4.0/" in notes and "cropped" in notes
        )
    with (
        ZipFile(DECK) as deck_zip,
        ZipFile(ROOT / "conference-talk-slides/assets/templates/aperture.potx") as template,
    ):
        for part in template.namelist():
            if part.startswith(
                ("ppt/slideMasters/", "ppt/slideLayouts/", "ppt/theme/")
            ) and not part.endswith(".rels"):
                assert XML.tostring(XML.fromstring(deck_zip.read(part))) == XML.tostring(
                    XML.fromstring(template.read(part))
                )
