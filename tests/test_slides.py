import sys
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Self

import pytest

from scripts import slides
from scripts.common import ScriptError


class FakePixmap:
    def __init__(self, colorspace: str, matrix: object) -> None:
        self.colorspace = SimpleNamespace(name=colorspace)
        self.matrix = matrix

    def save(self, path: Path, output: str) -> None:
        path.write_bytes(f"{output}:{self.matrix}".encode())


class FakePage:
    def __init__(self, width: int, colorspace: str = "RGB") -> None:
        self.rect = SimpleNamespace(width=width)
        self.colorspace = colorspace

    def get_pixmap(self, matrix: object, alpha: bool) -> FakePixmap:
        assert alpha is False
        return FakePixmap(self.colorspace, matrix)


class FakeDocument:
    def __init__(self, pages: list[FakePage]) -> None:
        self.pages = pages

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def __len__(self) -> int:
        return len(self.pages)

    def __iter__(self) -> Iterator[FakePage]:
        return iter(self.pages)


@pytest.fixture
def pymupdf(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Install a fake PyMuPDF whose document is `state.pages`."""
    state = SimpleNamespace(pages=[FakePage(200)], open_error=None, conversions=0)

    def open_document(_path: Path) -> FakeDocument:
        if state.open_error:
            raise state.open_error
        return FakeDocument(state.pages)

    def convert(_colorspace: object, source: FakePixmap) -> FakePixmap:
        state.conversions += 1
        return FakePixmap("RGB", source.matrix)

    module = SimpleNamespace(
        csRGB=SimpleNamespace(name="RGB"),
        Matrix=lambda x, y: (x, y),
        Pixmap=convert,
        open=open_document,
    )
    monkeypatch.setitem(sys.modules, "pymupdf", module)
    return state


@pytest.fixture
def pdf(tmp_path: Path) -> Path:
    path = tmp_path / "deck.pdf"
    path.write_bytes(b"%PDF-1.4\n")
    return path


def test_renders_every_page_scaled_to_the_target_width(
    pymupdf: SimpleNamespace,
    pdf: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    pymupdf.pages = [FakePage(200), FakePage(600), FakePage(1200)]
    out = tmp_path / "out"

    count = slides.pdf_to_images(pdf, out)

    assert count == 3
    assert {p.name: p.read_bytes() for p in out.iterdir()} == {
        "deck-01.png": b"png:(6.0, 6.0)",
        "deck-02.png": b"png:(2.0, 2.0)",
        "deck-03.png": b"png:(1.0, 1.0)",
    }
    printed = capsys.readouterr().out
    assert "Found 3 pages" in printed
    assert "Saved: deck-02.png" in printed
    assert "Successfully converted 3 pages" in printed


def test_prefix_replaces_the_pdf_name(
    pymupdf: SimpleNamespace, pdf: Path, tmp_path: Path
) -> None:
    slides.pdf_to_images(pdf, tmp_path / "out", prefix="talk")

    assert [p.name for p in (tmp_path / "out").iterdir()] == ["talk-01.png"]


def test_empty_prefix_falls_back_to_slide(
    pymupdf: SimpleNamespace, pdf: Path, tmp_path: Path
) -> None:
    slides.pdf_to_images(pdf, tmp_path / "out", prefix="")

    assert [p.name for p in (tmp_path / "out").iterdir()] == ["slide-01.png"]


def test_converts_pages_that_are_not_rgb(
    pymupdf: SimpleNamespace, pdf: Path, tmp_path: Path
) -> None:
    pymupdf.pages = [FakePage(200, "CMYK"), FakePage(200)]

    slides.pdf_to_images(pdf, tmp_path / "out")

    assert pymupdf.conversions == 1


def test_creates_missing_output_directories(
    pymupdf: SimpleNamespace, pdf: Path, tmp_path: Path
) -> None:
    out = tmp_path / "a" / "b"

    slides.pdf_to_images(pdf, out)

    assert out.is_dir()


def test_accepts_an_uppercase_pdf_extension(
    pymupdf: SimpleNamespace, tmp_path: Path
) -> None:
    upper = tmp_path / "DECK.PDF"
    upper.write_bytes(b"%PDF-1.4\n")

    assert slides.pdf_to_images(upper, tmp_path / "out") == 1


def test_rejects_a_missing_file(pymupdf: SimpleNamespace, tmp_path: Path) -> None:
    with pytest.raises(ScriptError, match="PDF file not found"):
        slides.pdf_to_images(tmp_path / "missing.pdf", tmp_path / "out")


def test_rejects_a_file_that_is_not_a_pdf(
    pymupdf: SimpleNamespace, tmp_path: Path
) -> None:
    notes = tmp_path / "notes.txt"
    notes.write_text("hello")

    with pytest.raises(ScriptError, match="File is not a PDF"):
        slides.pdf_to_images(notes, tmp_path / "out")


def test_reports_pymupdf_failures_as_script_errors(
    pymupdf: SimpleNamespace, pdf: Path, tmp_path: Path
) -> None:
    pymupdf.open_error = RuntimeError("corrupt file")

    with pytest.raises(
        ScriptError, match="Failed to convert PDF: corrupt file"
    ) as raised:
        slides.pdf_to_images(pdf, tmp_path / "out")

    assert isinstance(raised.value.__cause__, RuntimeError)
