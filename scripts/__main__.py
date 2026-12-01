"""Command line entry point: `python -m scripts <command>`."""

import argparse
import pathlib
from collections.abc import Sequence
from datetime import date

from . import projects, slides
from .common import ROOT_DIR, ScriptError, console
from .posts import devto, importer, medium, talentlms

POST_SOURCES = {
    "medium": (medium.fetch_posts, medium.DEFAULT_FEED),
    "devto": (devto.fetch_posts, devto.DEFAULT_FEED),
    "talentlms": (talentlms.fetch_posts, talentlms.DEFAULT_FEED),
}


def _run_posts(args: argparse.Namespace) -> None:
    fetch_posts, _ = POST_SOURCES[args.source]
    importer.run(fetch_posts, args.feed_url, args.since, args.yes)


def _run_slides(args: argparse.Namespace) -> None:
    slides.pdf_to_images(
        args.pdf.resolve(), args.output.resolve(), dpi=args.dpi, prefix=args.prefix
    )


def _add_since(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--since",
        type=date.fromisoformat,
        metavar="YYYY-MM-DD",
        help="Only import items dated on or after this day (default: everything)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m scripts", description="Blog content import and asset scripts"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    posts = commands.add_parser("posts", help="Import posts as Hugo content")
    sources = posts.add_subparsers(dest="source", required=True)
    for name, (_, default_feed) in POST_SOURCES.items():
        source = sources.add_parser(name, help=f"Fetch posts from {name}")
        source.add_argument(
            "--feed-url",
            default=default_feed,
            help=f"Feed URL (default: {default_feed})",
        )
        _add_since(source)
        source.add_argument(
            "--yes", action="store_true", help="Import every post without asking"
        )
        source.set_defaults(handler=_run_posts)

    slide_parser = commands.add_parser(
        "slides", help="Convert PDF presentation pages to PNG images"
    )
    slide_parser.add_argument(
        "pdf", type=pathlib.Path, help="Path to the PDF file to convert"
    )
    slide_parser.add_argument(
        "-o",
        "--output",
        type=pathlib.Path,
        default=slides.DEFAULT_OUTPUT_DIR,
        help=(
            "Output directory for PNG images "
            f"(default: {slides.DEFAULT_OUTPUT_DIR.relative_to(ROOT_DIR)})"
        ),
    )
    slide_parser.add_argument(
        "-d",
        "--dpi",
        type=int,
        default=slides.DEFAULT_DPI,
        help=f"Resolution in DPI (default: {slides.DEFAULT_DPI})",
    )
    slide_parser.add_argument(
        "-p",
        "--prefix",
        help="Prefix for output filenames (default: PDF filename without extension)",
    )
    slide_parser.set_defaults(handler=_run_slides)

    project_parser = commands.add_parser(
        "projects", help="Save the project mini sites' feeds as Hugo data"
    )
    project_parser.set_defaults(handler=lambda _args: projects.fetch_projects())
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run a command and return the process exit code."""
    args = build_parser().parse_args(argv)
    try:
        args.handler(args)
    except ScriptError as err:
        console.print(f"Error: {err}", style="error", markup=False)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
