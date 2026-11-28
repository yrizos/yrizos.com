"""Convert the pages of a PDF presentation into PNG images."""

import pathlib

from .common import BLOG_DIR, ScriptError

DEFAULT_OUTPUT_DIR = BLOG_DIR / "assets/images/slides"
DEFAULT_DPI = 300
MAX_WIDTH = 1200


def pdf_to_images(
    pdf_path: pathlib.Path,
    output_dir: pathlib.Path,
    dpi: int = DEFAULT_DPI,
    prefix: str | None = None,
) -> int:
    """Render each PDF page to `<prefix>-NN.png` and return the page count.

    Pages are scaled to MAX_WIDTH pixels wide, so `dpi` is only reported.
    The prefix defaults to the PDF's file name without its extension.
    """
    import pymupdf  # imported here so other commands do not load it

    if not pdf_path.exists():
        raise ScriptError(f"PDF file not found: {pdf_path}")
    if pdf_path.suffix.lower() != ".pdf":
        raise ScriptError(f"File is not a PDF: {pdf_path}")

    label = pdf_path.stem if prefix is None else prefix
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Converting PDF: {pdf_path.name}")
    print(f"Output directory: {output_dir}")
    print(f"DPI: {dpi}")

    try:
        with pymupdf.open(pdf_path) as document:
            page_count = len(document)
            print(f"Found {page_count} pages")

            for number, page in enumerate(document, start=1):
                zoom = MAX_WIDTH / page.rect.width
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
                if pixmap.colorspace.name != pymupdf.csRGB.name:
                    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pixmap)

                filename = f"{label or 'slide'}-{number:02d}.png"
                pixmap.save(output_dir / filename, output="png")
                print(f"Saved: {filename}")
    except (RuntimeError, ValueError, OSError) as err:
        raise ScriptError(f"Failed to convert PDF: {err}") from err

    print(f"\nSuccessfully converted {page_count} pages to PNG images")
    return page_count
