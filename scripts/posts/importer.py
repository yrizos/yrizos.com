"""Write fetched posts into the Hugo content tree, confirming each one first."""

import pathlib
import re
import tomllib
from collections.abc import Callable, Iterable
from datetime import date
from enum import StrEnum

import requests

from ..common import (
    BLOG_DIR,
    console,
    download_image,
    image_filename,
    quote_toml_ascii,
    render_front_matter,
)
from .model import BlogPost

POSTS_DIR = BLOG_DIR / "content/writing"
IMAGES_DIR = BLOG_DIR / "assets/images/writing"
WEB_IMAGE_PREFIX = pathlib.Path("images/writing")
IMAGE_REFERERS = {"medium.com": "https://medium.com/"}


FETCHED_FIELDS = frozenset(
    {
        "title",
        "date",
        "draft",
        "type",
        "canonical_url",
        "image",
        "imageAlt",
        "tags",
        "series_title",
        "series_order",
    }
)


class Decision(StrEnum):
    YES = "yes"
    NO = "no"
    EXIT = "exit"


DECISIONS = {
    "yes": Decision.YES,
    "y": Decision.YES,
    "no": Decision.NO,
    "n": Decision.NO,
    "exit": Decision.EXIT,
    "e": Decision.EXIT,
}


def read_front_matter(path: pathlib.Path) -> dict[str, object]:
    """Return the TOML front matter of an existing post, or {} when there is none."""
    if not path.exists():
        return {}
    match = re.match(r"\+\+\+\n(.*?)\n\+\+\+\n", path.read_text(encoding="utf-8"), re.S)
    return tomllib.loads(match.group(1)) if match else {}


def keep_unfetched_fields(
    fetched: dict[str, object], existing: dict[str, object]
) -> dict[str, object]:
    """Add the existing fields the fetch does not set, after the field they followed."""
    anchored: dict[str | None, dict[str, object]] = {}
    anchor: str | None = None
    for key, value in existing.items():
        if key in FETCHED_FIELDS:
            anchor = key
        elif key not in fetched:
            anchored.setdefault(anchor, {})[key] = value

    merged: dict[str, object] = dict(anchored.pop(None, {}))
    for key, value in fetched.items():
        merged[key] = value
        merged.update(anchored.pop(key, {}))
    for leftover in anchored.values():
        merged.update(leftover)
    return merged


def build_front_matter(
    post: BlogPost,
    image_web_path: pathlib.Path | None,
    existing: dict[str, object] | None = None,
) -> str:
    """Create the TOML front matter for a post.

    `existing` is the front matter already on disk. Its fields the fetch does not
    set, such as `description`, are kept.
    """
    fields: dict[str, object] = {
        "title": post.title,
        "date": post.date.isoformat(),
        "draft": False,
        "type": "posts",
        "canonical_url": post.original_url,
    }
    if image_web_path:
        fields["image"] = image_web_path.as_posix()
        fields["imageAlt"] = post.image_alt or ""
    if post.tags:
        fields["tags"] = post.tags
    if post.series_title:
        fields["series_title"] = post.series_title
    if post.series_order:
        fields["series_order"] = post.series_order
    if existing:
        fields = keep_unfetched_fields(fields, existing)
    return render_front_matter(fields, quote_toml_ascii)


FENCE = re.compile(r"(`{3,}|~{3,})")
INLINE_CODE = re.compile(r"``.+?``|`[^`\n]*`")
STAR_EMPHASIS = re.compile(r"(?<![*\w\\])\*(?![*\s])([^*\n]+?)(?<![*\s\\])\*(?![*\w])")
CODE_PLACEHOLDER = "\x00{}\x00"


def _underscore_line(line: str) -> str:
    """Turn `*italic*` into `_italic_` on one line, leaving inline code alone."""
    spans: list[str] = []

    def mask(match: re.Match[str]) -> str:
        spans.append(match.group())
        return CODE_PLACEHOLDER.format(len(spans) - 1)

    masked = STAR_EMPHASIS.sub(r"_\1_", INLINE_CODE.sub(mask, line))
    for index, span in enumerate(spans):
        masked = masked.replace(CODE_PLACEHOLDER.format(index), span)
    return masked


def normalize_emphasis(text: str) -> str:
    """Write italics as `_italic_` whatever the source used.

    Bold, bullets, math like `2 * 3`, escaped asterisks, intraword asterisks,
    inline code and fenced code blocks are left as they are.
    """
    lines = []
    fence = ""
    for line in text.split("\n"):
        opening = FENCE.match(line.lstrip())
        if fence:
            if (
                opening
                and opening.group()[0] == fence[0]
                and len(opening.group()) >= len(fence)
                and not line.lstrip()[len(opening.group()) :].strip()
            ):
                fence = ""
            lines.append(line)
        elif opening:
            fence = opening.group()
            lines.append(line)
        else:
            lines.append(_underscore_line(line))
    return "\n".join(lines)


def normalize_markdown(text: str) -> str:
    """Match the pre-commit hooks: LF endings, no trailing spaces, one final newline.

    A trailing double space on a non-blank line is kept because Markdown reads it
    as a hard line break.
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cleaned = []
    for line in lines:
        stripped = line.rstrip()
        cleaned.append(
            stripped + "  " if stripped and line.endswith("  ") else stripped
        )
    return "\n".join(cleaned).rstrip("\n") + "\n"


BODY_IMAGE = re.compile(r"(!\[[^\]]*\]\()(https?://[^)\s]+)(\))")


def localize_body_images(post: BlogPost, images_dir: pathlib.Path) -> str:
    """Download the images the body links to and point the body at the local copies."""
    filenames: dict[str, str] = {}

    def replace(match: re.Match[str]) -> str:
        url = match.group(2)
        if url not in filenames:
            filenames[url] = image_filename(f"{post.slug}-{len(filenames) + 1}", url)
            download_image(url, images_dir / filenames[url], IMAGE_REFERERS)
        web_path = f"/{WEB_IMAGE_PREFIX.as_posix()}/{filenames[url]}"
        return f"{match.group(1)}{web_path}{match.group(3)}"

    return BODY_IMAGE.sub(replace, post.markdown_body)


def write_post(
    post: BlogPost,
    posts_dir: pathlib.Path = POSTS_DIR,
    images_dir: pathlib.Path = IMAGES_DIR,
) -> None:
    """Write the Hugo content file and download the post and body images."""
    posts_dir.mkdir(parents=True, exist_ok=True)

    image_web_path: pathlib.Path | None = None
    if post.image_url:
        filename = image_filename(post.slug, post.image_url)
        download_image(post.image_url, images_dir / filename, IMAGE_REFERERS)
        image_web_path = WEB_IMAGE_PREFIX / filename

    body = localize_body_images(post, images_dir)
    path = posts_dir / f"{post.slug}.md"
    front_matter = build_front_matter(post, image_web_path, read_front_matter(path))
    path.write_text(
        normalize_markdown(f"{front_matter}\n\n{normalize_emphasis(body)}"),
        encoding="utf-8",
    )


def prompt_for_post(post: BlogPost) -> Decision:
    """Ask whether to import a post, repeating until the answer is understood."""
    console.print(
        f"\n[choice]{post.title}[/choice]\n"
        f"  Published: {post.date.strftime('%Y-%m-%d')}\n"
        f"  URL: {post.original_url}"
    )
    while True:
        answer = (
            console.input("[prompt]Import this post? (yes/no/exit): [/prompt]")
            .strip()
            .lower()
        )
        if decision := DECISIONS.get(answer):
            return decision
        console.print("Please answer with 'yes', 'no', or 'exit'.", style="error")


def process_posts(posts: Iterable[BlogPost], assume_yes: bool = False) -> None:
    """Write the posts the user accepts, or every post when `assume_yes` is set."""
    for post in posts:
        decision = Decision.YES if assume_yes else prompt_for_post(post)
        if decision is Decision.EXIT:
            break
        if decision is Decision.NO:
            console.print(f"Skipping: {post.title}", style="choice")
            continue
        try:
            write_post(post)
        except (requests.RequestException, OSError) as err:
            console.print(f"Failed to save '{post.title}': {err}", style="error")
        else:
            console.print(f"[green]Saved:[/green] {post.title}")


def run(
    fetch_posts: Callable[[str], list[BlogPost]],
    feed_url: str,
    since: date | None = None,
    assume_yes: bool = False,
) -> None:
    """Fetch posts from a feed and process them, leaving out any before `since`."""
    posts = fetch_posts(feed_url)
    if since:
        posts = [post for post in posts if post.date.date() >= since]
    if not posts:
        console.print("No posts found to process.", style="error")
        return
    process_posts(posts, assume_yes)
