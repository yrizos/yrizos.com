"""Helpers shared by the post, book and slide scripts."""

import json
import pathlib
from collections.abc import Callable, Mapping
from urllib.parse import urlsplit

import requests
from rich.console import Console
from rich.theme import Theme

type Quote = Callable[[str], str]

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
BLOG_DIR = ROOT_DIR / "blog"

IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".gif", ".webp"})
DOWNLOAD_TIMEOUT = 30
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
}

console = Console(
    theme=Theme({"prompt": "bold cyan", "choice": "bold green", "error": "bold red"})
)


class ScriptError(Exception):
    """A failure the CLI reports to the user before exiting non-zero."""


def image_filename(slug: str, image_url: str) -> str:
    """Name an image after its slug, keeping the URL's extension when recognised."""
    suffix = pathlib.Path(urlsplit(image_url).path).suffix.lower()
    if suffix not in IMAGE_SUFFIXES:
        suffix = ".jpg"
    return f"{slug}{suffix}"


def download_image(
    url: str, destination: pathlib.Path, referers: Mapping[str, str] | None = None
) -> None:
    """Download an image.

    `referers` maps a host name to the Referer header to send when the URL
    contains that host, for sites that reject image requests without one.
    """
    headers = dict(BROWSER_HEADERS)
    for host, referer in (referers or {}).items():
        if host in url:
            headers["Referer"] = referer
            break

    with requests.Session() as session:
        session.headers.update(headers)
        response = session.get(url, timeout=DOWNLOAD_TIMEOUT)
        response.raise_for_status()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(response.content)


def quote_toml(text: str) -> str:
    """Quote a TOML string, leaving non-ASCII characters as they are."""
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def quote_toml_ascii(text: str) -> str:
    """Quote a TOML string, escaping non-ASCII characters as \\uXXXX."""
    return json.dumps(text)


def toml_value(value: object, quote: Quote = quote_toml) -> str:
    """Serialize a bool, number, string or list of strings as a TOML value."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return str(value)
    if isinstance(value, list | tuple):
        return f"[{', '.join(quote(str(item)) for item in value)}]"
    return quote(str(value))


def render_front_matter(fields: Mapping[str, object], quote: Quote = quote_toml) -> str:
    """Render fields as a TOML front matter block fenced by `+++`."""
    lines = [f"{key} = {toml_value(value, quote)}" for key, value in fields.items()]
    return "\n".join(["+++", *lines, "+++"])
