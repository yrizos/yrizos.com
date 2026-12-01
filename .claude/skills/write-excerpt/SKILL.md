---
name: write-excerpt
description: Write the homepage and writing archive excerpt for one post or talk. Needs the file to work on.
---

# Write an excerpt

Work on the one file the user names. Read the full article first.

Write a dedicated excerpt for the homepage and writing archive. Use the same excerpt as the article's meta description by default.

- Write about the core of the article. Never write about a minor detail, an example or a side section.
- Make it engaging enough to draw people into the article, without spoiling it.
- Write exactly one paragraph, never two. It does 1 or 2 jobs at most, such as the hook, the stakes, the question or what the reader will take away.
- The flow between sentences must be exceptional. Each sentence must lead into the next.
- Put the subject early. A reader seeing only the title and excerpt should understand what the piece is about and have a concrete reason to open it.
- For an essay, introduce the situation and the question it raises. Keep the answer, the mechanism, or the outcome for the article. For a practical piece, state the problem and what the reader will be able to understand or do after reading.
- Use a concrete detail from the article only when it carries the core, and match its tone. Write the excerpt for someone choosing what to read. The opening paragraph serves a reader who has already chosen.
- Write a separate meta description only when the excerpt depends on context visible on the site or takes too long to identify the subject in a search result.

For a presentation in `blog/content/speaking/`, mention the venue in the excerpt when the front matter has one. Use `venue`, and `event` if it helps.

Before returning the excerpt, read it with the title alone. Can you tell what the piece is about? Is there still a specific question you want the article to answer? Is it about the core and not a minor detail? Does the paragraph do 1 or 2 jobs at most, and does it flow?

## Where it goes

- The excerpt goes in the `description` front matter field.
- A separate meta description goes in `meta_description`.
- Replace an existing value.
- Keep the section's front matter format: TOML in `writing`, YAML in `speaking`.

Report the excerpt. Do not commit.
