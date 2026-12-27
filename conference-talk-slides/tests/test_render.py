"""Simulate external renderer behavior. No Office process or network in CI."""

import importlib.util
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def renderer(monkeypatch):
    spec = importlib.util.spec_from_file_location("conference_render", SCRIPTS / "render.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.sys, "platform", "linux")
    monkeypatch.setattr(module.shutil, "which", lambda command: "soffice")
    return module


@pytest.mark.parametrize("platform", ["linux", "win32"])
def test_render_never_replaces_an_existing_sibling_pdf(renderer, tmp_path, monkeypatch, platform):
    deck = tmp_path / "meeting.pptx"
    existing = tmp_path / "meeting.pdf"
    target = tmp_path / "different name.pdf"
    existing.write_bytes(b"approved")
    monkeypatch.setattr(renderer.sys, "platform", platform)
    calls = []

    def fake_process(args, check):
        assert check
        calls.append(args)
        if platform == "linux":
            path = Path(args[args.index("--outdir") + 1]) / "meeting.pdf"
            assert any(arg.startswith("-env:UserInstallation=file:") for arg in args)
        else:
            path = Path(args[args.index("-Pdf") + 1])
            assert Path(args[args.index("-File") + 1]).is_file()
            assert "-NoProfile" in args
        assert path.parent != tmp_path
        path.write_bytes(b"%PDF-1.7\n")

    monkeypatch.setattr(renderer.subprocess, "run", fake_process)
    assert renderer.export_pdf(deck, target)
    assert existing.read_bytes() == b"approved"
    assert target.read_bytes() == b"%PDF-1.7\n"
    with pytest.raises(FileExistsError):
        renderer.export_pdf(deck, target)
    assert len(calls) == 1


@pytest.mark.parametrize("empty", [True, False])
def test_success_exit_with_no_valid_pdf_is_not_success(renderer, monkeypatch, tmp_path, empty):
    def fake_process(args, check):
        if not empty:
            (Path(args[args.index("--outdir") + 1]) / "demo.pdf").write_bytes(b"not a PDF")

    monkeypatch.setattr(renderer.subprocess, "run", fake_process)
    destination = tmp_path / "target.pdf"
    with pytest.raises(ValueError, match="PDF"):
        renderer.export_pdf(tmp_path / "demo.pptx", destination)
    assert not destination.exists()
