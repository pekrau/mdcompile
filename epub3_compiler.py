"Compile Markdown file(s) to EPUB3."

import constants
from compiler import Compiler
import epublication
from html_mixin import HtmlMixin
import utils


class Epub3Compiler(HtmlMixin, Compiler):
    "Compile Markdown file(s) to EPUB3."

    STANDARD_CSS = """body {
  font-family: Helvetica, Arial, sans-serif;
  background-color: white;
}
blockquote {
  font-family: Garamond, 'Times New Roman', serif;
  margin: 2em;
  padding-left: 1em;
  border-left: 0.5em solid lightgray;
}
mark {
  font-family: 'Courier New', monospace;
  background-color: bisque;
}
hr {
    border-style: solid;
    border-color: gainsboro;
    margin: 1em 3em;
}
pre code {
  display: block;
  padding-left: 2em;
  padding-top: 1em;
  padding-bottom: 1em;
  background: whitesmoke;
}
ol.toc {
  list-style: none;
}
a.contrast {
  color: black;
}"""

    def write_initialize(self, output_filepath):
        "Set up the EPUB3 document."
        self.output_filepath = output_filepath.with_suffix(".epub")

        self.document = epublication.Document(
            self.text.title,
            self.text.identifier,
            language=self.text.language,
            creators=self.text.authors,
            contributors=[f"mdcompile {constants.__version__}"],
            type="book" if self.text.subtexts else "essay",
            description=self.text.frontmatter.get("description"),
            subject=self.text.frontmatter.get("subject"),
            publisher=self.text.frontmatter.get("publisher"),
            rights=self.text.frontmatter.get("rights"),
            date=self.text.modified.isoformat(),
            toc=True,
            basic_style=False,
        )
        self.document.add_style("standard", self.STANDARD_CSS)

        self.stack = []
        self.within_footnote = None

    def write_toc(self):
        "Set up TOC. Not needed; 'self.document.write' generates the TOC."
        pass

    def write_title_page(self):
        "Write the title page. If no subtexts, this is all content except references."
        title = self.tx("Title page") if self.text.subtexts else self.text.title
        self.current_section = epublication.Section(title, add_title=False)
        self.document.add_section(self.current_section)
        self.stack = [self.current_section.body]
        super().write_title_page()

    def write_text_initialize(self, text):
        "Set up for the next text. Outputs the text title. Adds section to TOC."
        title = text.ordinal_title
        self.current_section = text.section = epublication.Section(
            title, add_title=False, name=text.identifier
        )
        if text.supertext is self.text:  # First-level subtext; chapter.
            self.document.add_section(self.current_section)
        else:
            text.supertext.section.add_section(self.current_section)
        self.stack = [self.current_section.body]

    def write_heading(self, heading, level):
        "Write heading at the specified level."
        with self.element(f"h{min(level, constants.MAX_LEVEL)}"):
            self.append(heading)

    def write_footnotes_chapter(self, text):
        "Write out footnotes for the chapter, if that mode and any footnotes."
        if not self.footnotes_location == constants.FOOTNOTES_CHAPTER:
            return
        if not text.footnotes:
            return
        self.current_section = epublication.Section(
            self.tx("Footnotes"), add_title=2, name=f"{text.identifier}-footnotes"
        )
        sections = list(self.document.sections.values())
        sections[-1].add_section(self.current_section)
        self.stack = [self.current_section.body]
        self.write_footnotes(text)

    def write_footnotes_book(self):
        "Write out footnotes for the book, if that mode and any footnotes."
        if not self.footnotes_location == constants.FOOTNOTES_BOOK:
            return
        if not self.text.footnotes:
            return
        self.current_section = epublication.Section(self.tx("Footnotes"))
        self.document.add_section(self.current_section)
        self.stack = [self.current_section.body]
        self.write_footnotes(self.text)

    def write_references(self):
        "Write the references section."
        assert self.referenced
        if not self.text.subtexts:
            self.write_spacing(3)
        title = self.tx("References")
        if self.text.subtexts:  # Book; references in a separate section.
            self.current_section = epublication.Section(title)
            self.document.add_section(self.current_section)
            self.stack = [self.current_section.body]
        else:  # Essay; references after the text; no new section.
            with self.element("h3"):
                self.append(title)
        self.write_references_entries()

    def write_index(self):
        "Write the index section. Only for book."
        assert self.index_terms
        self.current_section = epublication.Section(self.tx("Index"))
        self.document.add_section(self.current_section)
        self.stack = [self.current_section.body]
        self.write_index_entries()

    def write_finalize(self):
        "Write the EPUB3 contents to file."
        self.document.write(self.output_filepath)

    def get_footnote_href(self, token):
        "Href to the footnote definition in EPUB3 format."
        match self.footnotes_location:
            case constants.FOOTNOTES_TEXT:
                result = f"#{self.get_footnote_id(token)}"
            case constants.FOOTNOTES_CHAPTER:
                textid = token.meta["textid"]
                if textid == self.text.identifier:  # Title page.
                    result = f"#{self.get_footnote_id(token)}"
                else:
                    result = f"{textid}-footnotes.xhtml#{self.get_footnote_id(token)}"
            case constants.FOOTNOTES_BOOK:
                result = f"{self.tx('Footnotes')}.xhtml#{self.get_footnote_id(token)}"
        return result

    def get_footnote_id(self, token):
        "Id for the footnote definition for EPUB3 format."
        return f"__footnote__{token.meta['number']}"

    def get_ref_href(self, key, text):
        "Href to the reference in the text for EPUB3 format."
        return f"{text.identifier}.xhtml#{self.get_ref_id(key)}"

    def get_reference_href(self, token):
        "Href to the reference for EPUB3 format."
        if self.text.subtexts:
            return f"{self.tx('References')}.xhtml#{self.get_reference_id(token.meta['key'])}"
        else:
            return f"#{self.get_reference_id(token.meta['key'])}"

    def get_index_href(self, canonical):
        "Href to the index entry for EPUB3 format."
        # Used only when more than one subtext, i.e. a book.
        assert self.text.subtexts
        return f"{self.tx('Index')}.xhtml#{self.get_index_id(canonical)}"

    def get_indexed_href(self, canonical, text):
        "Href to the indexed term in the text in EPUB3 format."
        return f"{text.identifier}.xhtml#{self.get_indexed_id(canonical)}"
