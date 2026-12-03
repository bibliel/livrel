# Livrel

Livrel produces high-quality digital literary editions from Markdown sources.
This first release establishes project discovery, manifest validation, and the
command-line interface. Rendering and EPUB generation are not implemented yet.

## Development installation

Livrel uses [uv](https://docs.astral.sh/uv/) for development:

```bash
uv sync
```

The package also uses standard Python packaging metadata and can be installed
with any compatible Python package installer.

## Commands

Run commands from a project directory or one of its subdirectories:

```bash
uv run livrel validate
uv run livrel build --format html
uv run livrel clean
```

Use another project explicitly with:

```bash
uv run livrel --project /path/to/project validate
```

`validate` loads and validates `edition.yaml`. `build --format html` validates
the project, then reports that HTML generation is not implemented. `clean`
removes the project's `build/` directory when it exists.

## Manifest format

Create an `edition.yaml` file at the project root:

```yaml
work:
  title: "Twenty Thousand Leagues Under the Seas"
  author: "Jules Verne"
  language: fr
  first_published: 1870

edition:
  title: "Twenty Thousand Leagues Under the Seas"
  publisher: "Example Publisher"
  publication_date: "2026-12-03"
  source:
    description: "Reference edition"
    publication_date: 1871
  contributors:
    - name: "Example Editor"
      role: editor

content:
  - type: chapter
    path: text/chapter-01.md
  - type: preface
    path: text/preface.md
```

The schema rejects unknown fields. Content paths must be relative to the
project root, unique, and must not escape that root, including through symbolic
links. Supported content types currently include `chapter`, `part`,
`book-division`, `preface`, and `dedication`.

## Tests and quality checks

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Current limitations

Livrel does not yet parse Markdown, build a semantic document model, apply
editorial typography, render HTML, or generate EPUB files.
