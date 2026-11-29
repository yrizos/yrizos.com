---
name: add-book
description: Add a book to the reading page. Asks for title, author, order and category, then finds the ISBN, the Goodreads link, the cover and the description.
---

# Add a book

## Ask

Ask the user for these four values in one message. Skip any value they already gave.

- Title
- Author
- Order, which defaults to 1000 when the user gives none
- Category, one of `currently-reading`, `non-fiction` or `fiction`

Books sort by order ascending, then by title.

## Find the ISBN

When the user gave no ISBN, always search the web for it before running the command. Pass the ISBN you find. Never run the command with an empty ISBN.

## Run

Run one command with the values quoted. Escape a single quote inside a value as `'\''`.

```bash
make book-add TITLE='<title>' AUTHOR='<author>' ISBN='<isbn>' ORDER=<order> CATEGORY=<category>
```

The command creates `blog/content/reading/<title>-<author>.md`. It then looks up the Goodreads link, the cover and the description, and writes them into the file.

## Report

Tell the user which file was created. List every field the lookup left empty. A book with no `image` or no `goodreads_url` does not show on the reading page.

Do not commit and do not edit the file by hand.
