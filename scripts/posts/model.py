"""The BlogPost data transfer object."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class BlogPost:
    title: str
    slug: str
    date: datetime
    original_url: str
    markdown_body: str
    tags: tuple[str, ...] = ()
    image_url: str | None = None
    image_alt: str = ""
    series_title: str | None = None
    series_order: int | None = None
