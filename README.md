# Livrel

Livrel produces high-quality digital literary editions from Markdown sources.
Livrel provides project discovery, manifest validation, Markdown parsing, a
semantic AST, semantic HTML generation, and a command-line interface.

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
writes `build/html/index.html` and its assembled `build/html/style.css`. `clean`
removes the project's `build/` directory when it exists.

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
  editorial_profile: livrel-fr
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

## Editorial profiles

An editorial profile separates an edition's semantic document from its
typographic presentation. `livrel-fr` is the built-in default when
`edition.editorial_profile` is omitted, so existing manifests remain valid. It
applies an ordered set of rules to a disposable editorial AST and contributes
profile CSS after Livrel's shared technical CSS.

The profile is informed by selected French editorial conventions, including
references such as the *Lexique des règles typographiques en usage à
l'Imprimerie nationale*. It does not claim exhaustive compliance and does not
implement general spelling rules.

`livrel-fr` creates a disposable editorial AST for output formats. The
canonical AST remains the parsed Markdown representation used for validation,
AST inspection, and JSON serialization. At present, translated epigraphs gain
French guillemets with non-breaking spaces (`« … »`) in that editorial AST. The
source is responsible for avoiding manually enclosing quotation marks when
that output is undesired; Livrel deliberately does not remove or detect them.

The profile CSS applies selected digital adaptations: translated foreign
epigraphs are visually distinct from their upright translations, epigraphs use
a compact right-aligned composition, and attribution authors use OpenType small
caps when the selected font supports them. In print, the epigraph width targets
two-fifths of the reading measure; narrow screens use a wider responsive
fallback. CSS cannot measure verse lines, so verse alignment uses `fit-content`
with a readable constrained fallback rather than exact longest-line
measurement.

### Editorial rules

Rules are format-independent Python objects. Each one may transform the
temporary AST, contribute target-specific CSS, or do both. The active
`livrel-fr` catalogue is ordered deliberately:

1. `FR-EPG-001` — epigraph translation guillemets;
2. `FR-PUN-001` — French punctuation spacing;
3. `FR-PAR-001` — main-body paragraph indentation;
4. `FR-EPG-002` — epigraph composition;
5. `FR-TIT-001` — title and heading composition;
6. `FR-CIT-001` — block quotation composition;
7. `FR-SEP-001` — thematic break composition;
8. `FR-VER-001` — verse and stanza composition;
9. `FR-BLK-001` — semantic block and inscription composition.

The canonical AST is never passed back to serialization after a profile is
applied. New built-in profiles or rules are registered explicitly; Livrel does
not load external plugins dynamically.

Rules are organized by editorial domain. AST-only rules provide no CSS;
CSS-only rules contribute one identified packaged stylesheet. The generated
stylesheet always assembles shared technical HTML CSS first, then CSS from the
active rules in profile order. Shared base CSS covers rendering infrastructure,
reader presentation, links, abbreviations, dark mode, and print colors; rule
CSS covers editorial composition. CSS comments identify each rule resource.

`FR-PUN-001` uses the following spacing table in eligible French prose:

| Character | Before | After |
| --- | --- | --- |
| `,` `.` | none | word space |
| `;` `!` `?` | narrow non-breaking space | word space |
| `:` | non-breaking space | word space |
| `–` | word space | word space |
| `«` | word space | non-breaking space |
| `»` | non-breaking space | word space |
| `(` `[` | word space | none |
| `)` `]` | none | word space |

URLs, link destinations, abbreviations, foreign-language spans, verse, and
preserved semantic blocks are intentionally excluded. Punctuation handling
preserves inline structure and normalizes eligible whitespace across adjacent
inline nodes when safe. Ambiguous source text at more complex inline boundaries
is left unchanged rather than flattened or rewritten.

## Tests and quality checks

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Current limitations

Livrel does not yet support Markdown tables, images, code blocks, footnotes,
notes, advanced internal-link resolution, editorial typography transformations,
or EPUB generation.

Implicit heading anchors are not generated or validated. A local link with a
fragment is reported as a broken internal anchor unless an explicitly supported
anchor mechanism is added in a future release.
