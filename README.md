mdcompile
=========

Compile Markdown file(s) into a book in DOCX, PDF, EPUB3 or HTML format,
handling chapter and section hierarchy, indexed terms and references.

```
Usage: mdcompile [OPTIONS] [INPUTPATH] [OUTPUTPATH]

  Command-line tool to compile Markdown file(s) into a book in DOCX, PDF,
  EPUB3 or HTML format, handling chapter and section hierarchy, indexed terms
  and references.

Positional arguments:
  [INPUTPATH]   Directory or Markdown file to compile. If directory, there
                must be a file 'main.md' in it.
  [OUTPUTPATH]  Output file path (optional). Computed from INPUTPATH if not
                given.

Options:
  -h, --help  Show this message and exit.
  --version   Show the version and exit.
  -D, --docx  Generate DOCX format file.
  -P, --pdf   Generate PDF format file.
  -E, --epub  Generate EPUB3 format file.
  -H, --html  Generate HTML format file.
  --all       Generate files for all output formats.
```

## Usage

**Recommended:** Invoke the `mdcompile` tool using `uvx`
(see [uv](https://docs.astral.sh/uv/),
especially [Running tools](https://docs.astral.sh/uv/guides/tools/#running-tools)):

```
uvx mdcompile inputfile_or_dir --epub
```

Use the output option of your choice.

**Alternative 1:** Install the `mdcompile` tool using `pipx`. It will be globally
available.

```
pipx mdcompile
mdcompile inputfile_or_dir --epub
```

**Alternative 2:** Create a virtual environment, activate it and install
the `mdcompile` tool into it using `pip`:

```
pip install mdcompile
mdcompile inputfile_or_dir --epub
```

## Input

The input path may be an existing directory containing Markdown files,
or a single Markdown file. A Markdown file must have the file extension `.md`.

If the input path is a file, it will be the only Markdown file to be
compiled. A document prepared from a single Markdown file will have
neither a table of contents nor an index.

If the input path is a directory, the Markdown files and
subdirectories within it will be compiled. The directory structure
must be as follows:

- The top directory must contain a `main.md` file.
  It contains frontmatter entries (see below) and a text preamble.
  These are optional; the file may be empty.

- Each subdirectory may contain its own `main.md` file, but it is
  optional.

- Each Markdown file and subdirectory on the first level are compiled
  into chapters of the document.

- The first-level subdirectory's Markdown files and its subdirectories
  are compiled into sections of the chapter, recursively.

- If there is no `include` section in the `main.md` file of a
  directory, the Markdown files and/or subdirectories in the directory
  will be added to the document in lexicographic order by file name.

The Markdown files may contain frontmatter in YAML dictionary
format. The following entries are effective in all Markdown files:

- `title`: The title of the document (if the top `main.md` file) or
  title of the chapter or section. Default: the name of the file or
  directory, changing any underscore '_' characters to blanks.

- `subtitle`: The subtitle of the document, chapter or section. Default: none.

The following frontmatter entries are effective only when provided in the
Markdown file `main.md` in a directory:

- `include`: List of all names of files and subdirectorites that are
  to be included as subsections. The order is significant.

- `exclude`: A list of the names of files in the same directory that are to
  be ignored.

The following frontmatter entries are effective only when provided in the top
Markdown file `main.md` for a document:

- `authors`: A list of strings giving the authors of the document or
   document. No default.

- `footnotes-location`: One of `document`, `chapter` or `text`
  (default): specifying where footnote definitions will be written.

- `references`: The path to the directory containing the bibliographic
  data files for the references. Default: none.  All `.bib` (BibTex),
  `.ris` (RIS) and `.csl` (CSL JSON) format files in that directory
  are read and its entries are read into the reference library, and
  are available for referencing (see Markdown extensions) in the
  texts.

- `reference-backlinks`: Boolean `true` or `false` (default): For each
  reference in the references section, write where it was used in the text.

- `paragraph-number`: Boolean `true` or `false` (default): Whether to
  write the number of each paragraph in the text.

The effect of the following frontmatter entries depends on the output format.
In any case, the are effective only when provided in the top
Markdown file `main.md` for a document:

- `language`: Default: `sv`.

- `identifier`: A unique identifier for the document.

- `description`: Description. Default: none.

- `subject`: Subject description, keywords. Default: none.

- `publisher`: Publisher. Default: none.

- `rights`: Copyright notice or similar. Default: none.


## Markdown extensions

The Markdown syntax defined by [CommonMark](https://commonmark.org/help/)
is supported. In addition, the following syntax extensions are supported:

- Footnote references `[^a-label]`, and the corresponding block `[^a-label]: ...`
  for the footnote definition.
  See [Markdown-it-py docs](https://mdit-py-plugins.readthedocs.io/en/latest/#footnotes)

- Autolinks, making bare `http(s)://` (and similar) URLs into clickable links.
  See [Markdown-it-py docs](https://mdit-py-plugins.readthedocs.io/en/latest/#gfm-autolinks)

- Subscript using `~down~`. Blanks must be escaped.
  See [Markdown-it-py docs](https://mdit-py-plugins.readthedocs.io/en/latest/#subscripts)

- Superscript using `^up^`. Blanks must be escaped.
  See [Markdown-it-py docs](https://mdit-py-plugins.readthedocs.io/en/latest/#superscripts)

- Replacements of certain text constructs, such as `(c)` to `©`.
  See [Markdown-it-py docs](https://markdown-it-py.readthedocs.io/en/latest/using.html#typographic-components)

- Indexing of terms using `[#term|canonical]`, where `term` is the
  word to be displayed, and `canonical` is the word to be added to the
  index. The shorter form `[#term]` can be used when the canonical
  term is the same as the displayed.

- References to literature using `[@identifier]` where `identifier` is
  the key to the entry in the reference library. See `references` above.

## Output

The output format(s) is determined by giving one or more format options.

An output path can be provided for giving the output file(s) an specific name.
If no output path is provided, it will default to the file name `document` (with
appropriate extension) in the same directory as the input file(s).

The extension of the output path can be used to determine the output format.
The implied format will be added to any format option provided.


## Known issues

- DOCX: Numbering of ordered lists is broken. Apparently, the
  underlying DOCX-generating package does not allow restarting the
  numbers for a new ordered list. https://github.com/pekrau/mdcompile/issues/72

- DOCX: Code blocks do not have light gray background. The underlying
  DOCX-generating package does not seem to have a simple way of
  allowing this.https://github.com/pekrau/mdcompile/issues/76

- DOCX: Internal links are not implemented. The underlying
  DOCX-generating package does not provide a simple way to do this.

- PDF: Code blocks do not have light gray background. The underlying
  PDF-generating package does not seem to honour this particular
  setting. https://github.com/pekrau/mdcompile/issues/75


## Software

This code has been lovingly hand-crafted. No AI tools were used in its development.

Written in Python https://www.python.org/ using:

- Markdown-it-py https://markdown-it-py.readthedocs.io/en/latest/index.html
- PyYAML https://pyyaml.org/
- python-docx https://python-docx.readthedocs.io/
- ReportLab https://www.reportlab.com/
- Click https://click.palletsprojects.com/
- epublication https://github.com/pekrau/epublication
- minixml https://github.com/pekrau/minixml