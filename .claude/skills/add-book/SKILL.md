---
name: add-book
description: Add a book to the reading page. Asks for title, author, isbn and order, then discovers the Goodreads link, cover and description.
---

# Add a book

## Ask

Ask the user for these four values in one message. Skip any value they already gave.

- Title
- Author
- ISBN
- Order, which defaults to 1000 when the user gives none

Books sort by order ascending, then by title.

## Run

Run one command with the values quoted. Escape a single quote inside a value as `'\''`.

```bash
make book-add TITLE='<title>' AUTHOR='<author>' ISBN='<isbn>' ORDER=<order>
```

The command creates `blog/content/reading/<title>-<author>.md`. It then looks up the Goodreads link, the cover and the description, and writes them into the file.

## Report

Tell the user which file was created. List every field the lookup left empty. A book with no `image` or no `goodreads_url` does not show on the reading page.

Do not commit and do not edit the file by hand.
