"""Compile Markdown file(s) into a book in DOCX, PDF, EPUB3 or HTML format,
handling chapter and section hierarchy, indexed terms and references.
"""

# # For debugging.
import icecream

icecream.install()

import pathlib
import time

import click
from referenceshandler.library import Library
from referenceshandler.styling import DefaultStyling

from . import constants
from . import __version__
from .compiler import Compiler
from .docx_writer import DocxWriter
from .pdf_writer import PdfWriter
from .epub_writer import EpubWriter
from .html_writer import HtmlWriter
from .text import read_texts, Text


@click.command()
@click.help_option("--help", "-h")
@click.option("--docx", "-D", is_flag=True, help="Generate DOCX format file.")
@click.option("--pdf", "-P", is_flag=True, help="Generate PDF format file.")
@click.option("--epub", "-E", is_flag=True, help="Generate EPUB3 format file.")
@click.option("--html", "-H", is_flag=True, help="Generate HTML format file.")
@click.option("--all", is_flag=True, help="Generate files for all output formats.")
@click.argument(
    "inputpath",
    default=None,
    type=click.Path(exists=True, resolve_path=True, path_type=pathlib.Path),
    help=f"Directory or Markdown file to compile. If directory, there must be a file '{constants.MAIN_FILENAME}' in it.",
)
@click.argument(
    "outputpath",
    default=None,
    type=click.Path(exists=False, path_type=pathlib.Path),
    help="Output file path (optional). Computed from INPUTPATH if not given.",
)
def cli(inputpath, outputpath, docx, pdf, epub, html, all):
    """Command-line tool to compile Markdown file(s) into a book in
    DOCX, PDF, EPUB3 or HTML format, handling chapter and section hierarchy,
    indexed terms and references.
    """

    total_timer = Timer()
    click.echo(f"mdcompile {__version__}")

    if not inputpath:
        raise click.UsageError("no INPUTPATH given")

    if outputpath:
        if outputpath.is_dir():
            outputpath = outputpath / constants.OUTPUT_FILENAME
        elif extension := outputpath.suffix.lower():
            match extension:
                case ".docx":
                    docx = True
                case ".pdf":
                    pdf = True
                case ".epub" | ".epub3":
                    epub = True
                case ".html":
                    html = True
                case _:
                    raise click.UsageError("unknown file extension in OUTPUTPATH")
    elif inputpath.is_dir():
        outputpath = inputpath / constants.OUTPUT_FILENAME
    else:
        outputpath = inputpath

    if all:
        docx = pdf = epub = html = True

    timer = Timer()
    if inputpath.is_dir():
        main = read_texts(inputpath)
    else:
        main = Text(inputpath)
    click.echo(f"{len(main)} Markdown files read in {timer}.")

    timer = Timer()
    # Read the references library.
    try:
        path = main.frontmatter["references"]
        path = main.filepath.parent.joinpath(path)
    except KeyError:
        reflib = {}
    else:
        reflib = Library()
        if path.is_dir():
            # XXX patch files need to be used in conjunction with parent file.
            for child in path.iterdir():
                reflib.read(child)
    click.echo(f"{len(reflib)} references read from '{path}' in {timer}.")

    timer = Timer()
    compiler = Compiler(reflib)
    try:
        compiler.parse(main)
    except ValueError as error:
        raise click.UsageError(str(error))
    else:
        click.echo(f"Parsed Markdown files in {timer}.")

    timer = Timer()
    try:
        compiler.preprocess()
    except ValueError as error:
        raise click.UsageError(str(error))
    else:
        click.echo(f"Preprocessed Markdown files in {timer}.")

    if compiler.reflib:
        click.echo(f"{len(compiler.referenced)} references used.")
        if compiler.unresolved_references:
            click.echo(click.style("Unresolved references:", fg="bright_red"), nl=False)
            click.echo(f" {', '.join(sorted(compiler.unresolved_references))}")
    else:
        click.echo(click.style("No 'reflib' defined.", fg="bright_red"), nl=False)
        click.echo(" No references resolved.")

    if len(main) == 1:
        click.echo("No index generated for a single Markdown file.")
    else:
        click.echo(f"{len(compiler.indexed)} terms indexed.")

    styling = DefaultStyling()
    any_output = False

    if docx:
        timer = Timer()
        writer = DocxWriter(main, compiler.referenced, styling, compiler.indexed)
        filepath = writer.write(outputpath)
        click.echo(f"Wrote '{filepath}' in {timer}.")
        any_output = True

    if pdf:
        timer = Timer()
        writer = PdfWriter(main, compiler.referenced, styling, compiler.indexed)
        filepath = writer.write(outputpath)
        click.echo(f"Wrote '{filepath}' in {timer}.")
        any_output = True

    if epub:
        timer = Timer()
        writer = EpubWriter(main, compiler.referenced, styling, compiler.indexed)
        filepath = writer.write(outputpath)
        click.echo(f"Wrote '{filepath}' in {timer}.")
        any_output = True

    if html:
        timer = Timer()
        writer = HtmlWriter(main, compiler.referenced, styling, compiler.indexed)
        filepath = writer.write(outputpath)
        click.echo(f"Wrote '{filepath}' in {timer}.")
        any_output = True

    if not any_output:
        click.echo(click.style("No file produced.", fg="bright_red"), nl=False)
        click.echo(" No output format was specified.")

    click.echo(f"Total CPU time {total_timer}")


class Timer:
    "CPU timer."

    def __init__(self):
        self.start = time.perf_counter()

    def __str__(self):
        return f"{round(1000 * (time.perf_counter() - self.start))} ms"


if __name__ == "__main__":
    cli()
