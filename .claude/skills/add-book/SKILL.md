---
name: add-book
description: Add a book to the reading page. Needs title, author, order and category.
---

# Add a book

Ask for these in one message. Skip values already given.

- Title
- Author
- Order, default 1000
- Category: `currently-reading`, `non-fiction` or `fiction`

Books sort by order ascending, then title.

Without a user-given ISBN, search the web for it first. Never run the command with an empty ISBN.

Run one command with quoted values. Escape a single quote in a value as `'\''`.

```bash
make book-add TITLE='<title>' AUTHOR='<author>' ISBN='<isbn>' ORDER=<order> CATEGORY=<category>
```

It creates `blog/content/reading/<title>-<author>.md`, then looks up the Goodreads link, cover and description and writes them into the file.

Report the created file and every field the lookup left empty. A book without `image` or `goodreads_url` does not show on the reading page.

Do not commit. Do not edit the file by hand.
