# Livrel

Livrel produces high-quality digital literary editions from Markdown sources.
This first release establishes project discovery, manifest validation, Markdown
parsing, a semantic AST, and the command-line interface. HTML rendering and EPUB
generation are not implemented yet.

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
uv run livrel validate --strict
uv run livrel validate --format json
uv run livrel build --format html
uv run livrel build --format ast
uv run livrel ast show
uv run livrel ast show --details
uv run livrel clean
```

Use another project explicitly with:

```bash
uv run livrel --project /path/to/project validate
```

`validate` checks the manifest, declared sources, structural headings, local
Markdown links, and source comments. Use `--strict` to treat warnings as
blocking, or `--format json` for machine-readable diagnostics. `build --format
ast` validates the project, parses all declared Markdown files, and writes a
versioned semantic AST to `build/ast/document.json`. `build --format html`
reports that HTML generation is not implemented. `clean` removes the project's
`build/` directory when it exists.

`ast show` reads the existing generated AST and displays its semantic hierarchy.
Use `--details` to show complete text values and full source locations.

## Semantic AST API

The public Python APIs are available to future renderers and integrations:

```python
from livrel.document import build_document
from livrel.serialization import deserialize_document, serialize_document

document = build_document(project)
payload = serialize_document(document, project.root)
restored_document = deserialize_document(payload, project.root)
```

The JSON payload is deterministic, uses explicit node-type discriminators, and
stores source paths relative to the project root. Markdown remains the canonical
source; the JSON file is a generated artifact.

## Epigraphs

Use an `epigraph` fenced directive for literary quotations:

```markdown
::: {.epigraph lang="grc" author="Lucien" source="Philopseudès"}
Ἴλεως, ἦν δ’ἐγὼ, ἔστω ὁ ἀνδριὰς.
:::
```

The optional attributes are `lang`, `author`, `source`, and `location`.
Language tags must use BCP 47 syntax; `grc` identifies Ancient Greek.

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
links. Supported content types currently include `work`, `chapter`, `part`,
`book-division`, `preface`, and `dedication`. Use `work` for a complete literary
work stored in a single Markdown source, such as a short story or novella.

## Tests and quality checks

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Current limitations

Livrel does not yet support Markdown tables, images, code blocks, footnotes,
notes, advanced internal-link resolution, editorial typography, HTML rendering,
or EPUB generation.

Implicit heading anchors are not generated or validated. A local link with a
fragment is reported as a broken internal anchor unless an explicitly supported
anchor mechanism is added in a future release.
