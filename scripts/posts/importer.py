"""Write fetched posts into the Hugo content tree, confirming each one first."""

import pathlib
from collections.abc import Callable, Iterable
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


def build_front_matter(post: BlogPost, image_web_path: pathlib.Path | None) -> str:
    """Create the TOML front matter for a post."""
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
    return render_front_matter(fields, quote_toml_ascii)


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


def write_post(
    post: BlogPost,
    posts_dir: pathlib.Path = POSTS_DIR,
    images_dir: pathlib.Path = IMAGES_DIR,
) -> None:
    """Write the Hugo content file and download the post image, if it has one."""
    posts_dir.mkdir(parents=True, exist_ok=True)

    image_web_path: pathlib.Path | None = None
    if post.image_url:
        filename = image_filename(post.slug, post.image_url)
        download_image(post.image_url, images_dir / filename, IMAGE_REFERERS)
        image_web_path = WEB_IMAGE_PREFIX / filename

    front_matter = build_front_matter(post, image_web_path)
    (posts_dir / f"{post.slug}.md").write_text(
        normalize_markdown(f"{front_matter}\n\n{post.markdown_body}"), encoding="utf-8"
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


def process_posts(posts: Iterable[BlogPost]) -> None:
    """Prompt for each post and write the ones the user accepts."""
    for post in posts:
        decision = prompt_for_post(post)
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


def run(fetch_posts: Callable[[str], list[BlogPost]], feed_url: str) -> None:
    """Fetch posts from a feed and process them."""
    posts = fetch_posts(feed_url)
    if not posts:
        console.print("No posts found to process.", style="error")
        return
    process_posts(posts)
