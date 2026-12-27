"""Import the PDF backend only when a PDF operation needs it."""

import warnings
from functools import cache


@cache
def load_pymupdf():
    """Load the binding once, leaving the caller's warning policy in place."""
    # SWIG's older abi3 wrappers omit __module__ while creating three builtin
    # types. Turning those import warnings into errors can crash the extension.
    # See PyMuPDF#4434 and swig/swig#2881. Keep both exceptions local to
    # this import. In particular, do not install process-wide exit hooks.
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r"^builtin type (SwigPyPacked|SwigPyObject|swigvarlink) has no __module__ attribute\Z",
            category=DeprecationWarning,
            module=r"^importlib\._bootstrap\Z",
        )
        # The binding can also report just swigvarlink at interpreter shutdown
        # using the filters cached at native type creation (PyMuPDF#3931).
        warnings.filterwarnings(
            "ignore",
            message=r"^builtin type swigvarlink has no __module__ attribute\Z",
            category=DeprecationWarning,
            module=r"^sys\Z",
        )
        import pymupdf as fitz

    return fitz
