"""Exercise the lazy PDF import without hiding other warnings or risking the test process."""

import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def test_cold_pdf_import_with_strict_deprecations():
    # Keep native initialization in a child. A regression can terminate the
    # interpreter before Python gets a chance to raise an exception.
    probe = """
import sys, warnings
sys.path.insert(0, sys.argv[1])
import crop_figure, detect_figures, ingest_pdf
assert "pymupdf" not in sys.modules
before = warnings.filters[:]
from pdf_backend import load_pymupdf
fitz = load_pymupdf()
assert fitz is load_pymupdf()
assert warnings.filters == before
with fitz.open() as doc:
    page = doc.new_page()
    page.insert_text((40, 40), "PDF smoke test")
    assert "PDF smoke test" in page.get_text()
    assert page.get_pixmap().width > 0
"""
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-Werror::DeprecationWarning", "-c", probe, str(SCRIPTS)],
        capture_output=True,
        check=False,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "DeprecationWarning" not in result.stderr


def test_unrelated_warnings_survive_import(tmp_path):
    message = "builtin type SwigPyObject has no __module__ attribute"
    # Simulate an upstream change and identical wording from another module.
    (tmp_path / "pymupdf.py").write_text(
        f"""
import warnings
for message, category, module in [
    ({message!r}, DeprecationWarning, "importlib._bootstrap"),
    ({message!r}, FutureWarning, "importlib._bootstrap"),
    ({message!r}, DeprecationWarning, "other_backend"),
    ({message!r} + " (new)", DeprecationWarning, "importlib._bootstrap"),
    ("new dependency warning", DeprecationWarning, "sys"),
]:
    warnings.warn_explicit(message, category, module, 1, module=module)
""",
        encoding="utf-8",
    )
    probe = f"""
import sys, warnings
sys.path[:0] = sys.argv[1:]
with warnings.catch_warnings(record=True) as seen:
    warnings.simplefilter("always")
    before = warnings.filters[:]
    import pdf_backend
    pdf_backend.load_pymupdf()
    assert before == warnings.filters
    warnings.warn_explicit({message!r}, DeprecationWarning, "after", 1, module="importlib._bootstrap")
assert [(w.category, str(w.message), w.filename) for w in seen] == [
    (FutureWarning, {message!r}, "importlib._bootstrap"),
    (DeprecationWarning, {message!r}, "other_backend"),
    (DeprecationWarning, {message!r} + " (new)", "importlib._bootstrap"),
    (DeprecationWarning, "new dependency warning", "sys"),
    (DeprecationWarning, {message!r}, "after"),
]
"""
    subprocess.run(
        [sys.executable, "-I", "-B", "-c", probe, str(tmp_path), str(SCRIPTS)],
        check=True,
        timeout=30,
    )


def test_module_entry_points_use_the_same_backend():
    # The scripts work both as files and as "python3 -m scripts.<name>".
    probe = """
from scripts import crop_figure, detect_figures, ingest_pdf
assert crop_figure.load_pymupdf is detect_figures.load_pymupdf is ingest_pdf.load_pymupdf
assert ingest_pdf.load_pymupdf().mupdf.FzErrorBase
"""
    subprocess.run(
        [sys.executable, "-B", "-E", "-s", "-Werror::DeprecationWarning", "-c", probe],
        cwd=SCRIPTS.parent,
        check=True,
        timeout=60,
    )
