"Write HTML."

import minixml

from . import constants
from . import utils
from .html_mixin import HtmlMixin
from .writer import Writer


class HtmlWriter(HtmlMixin, Writer):
    "Write HTML."

    STYLESHEET_HREF = "https://cdn.jsdelivr.net/npm/@picocss/pico@2/css/pico.min.css"

    def write_initialize(self, output_filepath):
        "Set up the HTML document."
        self.output_filepath = output_filepath.with_suffix(".html")

        self.document = minixml.Element("html")
        self.head = self.document.create("head")
        self.head.create("meta", charset="utf-8")
        self.head.create(
            "meta", name="viewport", content="width=device-width, initial-scale=1"
        )
        self.head.create("meta", name="DC.title", content=self.text.title)
        for author in self.text.authors:
            self.head.create("meta", name="DC.creator", content=author)
        for term in [
            "description",
            "subject",
            "type",
            "identifier",
            "language",
            "rights",
        ]:
            if content := self.text.frontmatter.get(term):
                self.head.create("meta", name=f"DC.{term}", content=content)
        self.head.create("title").append(self.text.title)
        self.head.create("link", rel="stylesheet", href=self.STYLESHEET_HREF)

        # Initial values.
        main = self.document.create("body").create("main")
        main["class"] = "container"
        self.stack = [main]

    def write_toc(self):
        "Write the table of contents (TOC)."
        self.write_spacing(5)
        with self.element("h1", id="__contents__"):
            self.append(self.tx("Contents"))
        with self.element("ol", style="list-style-type: none; margin-bottom: 0.5em;"):
            for subtext in self.text.subtexts:
                self.write_toc_subtext(subtext)
            if (
                self.text.footnotes
                and self.footnotes_location == constants.FOOTNOTES_BOOK
            ):
                with self.element("li"):
                    with self.element("a") as a:
                        a["href"] = "#__footnotes__"
                        a["class"] = "contrast"
                        a.append(self.tx("Footnotes"))
            if self.reflib is not None and self.reflib.used_count > 0:
                with self.element("li"):
                    with self.element("a") as a:
                        a["href"] = "#__references__"
                        a["class"] = "contrast"
                        a.append(self.tx("References"))
            if self.indexed:
                with self.element("li"):
                    with self.element("a") as a:
                        a["href"] = "#__index__"
                        a["class"] = "contrast"
                        a.append(self.tx("Index"))

    def write_toc_subtext(self, text):
        "Write TOC list for this text and recursively its subtexts."
        with self.element("li"):
            with self.element("a") as a:
                a["href"] = f"#{text.identifier}"
                a["class"] = "contrast"
                a.append(text.ordinal_title)
            if text.subtexts:
                with self.element(
                    "ol", style="list-style-type: none; margin-bottom: 0.5em;"
                ):
                    for subtext in text.subtexts:
                        self.write_toc_subtext(subtext)

    def write_text_initialize(self, text):
        "Set up for the next text."
        self.write_spacing(
            constants.MAX_LEVEL - min(text.level, constants.MAX_LEVEL) + 1
        )
        self.top.create("span", id=text.identifier)

    def write_heading(self, heading, level, **kwargs):
        "Write heading at the specified level."
        with self.element(f"h{min(level, constants.MAX_LEVEL)}", **kwargs):
            self.append(heading)
            self.append(" ")
            with self.element("a") as a:
                a["href"] = "#__contents__"
                a["style"] = "text-decoration: none;"
                self.append("⤴︎")

    def write_footnotes_chapter(self, text):
        "Write out footnotes for the chapter, if this mode, and if any footnotes."
        if self.footnotes_location != constants.FOOTNOTES_CHAPTER:
            return
        if not text.footnotes:
            return
        self.write_spacing(2)
        with self.element("h3"):
            self.append(self.tx("Footnotes"))
        self.write_footnotes(text)

    def write_footnotes_book(self):
        "Write out footnotes for the book, if this mode, and if any footnotes."
        if self.footnotes_location != constants.FOOTNOTES_BOOK:
            return
        if not self.text.footnotes:
            return
        self.write_spacing(5)
        self.write_heading(self.tx("Footnotes"), 2, id="__footnotes__")
        self.write_footnotes(self.text)

    def write_references(self):
        "Write the references section."
        assert self.reflib is not None
        assert self.reflib.used_count > 0
        title = self.tx("References")
        if self.text.subtexts:  # Book; references in a separate section.
            self.write_spacing(6)
            self.write_heading(title, 2)
            with self.element("a", id="__references__"):
                self.append(" ")  # Avoid problem with non-finished element in HTML.
        else:  # Essay; references after the text; no new section.
            self.write_spacing(3)
            self.write_heading(title, 4)
            with self.element("a", id="__references__"):
                self.append(" ")  # Avoid problem with non-finished element in HTML.
        self.write_references_entries()

    def write_index(self):
        "Write the index section. Only for book."
        assert self.indexed
        self.write_spacing(6)
        with self.element("a", id="__index__"):
            self.append(" ")  # Avoid problem with non-finished element in HTML.
        title = self.tx("Index")
        if self.text.subtexts:
            self.write_heading(title, 2)
        else:
            self.write_heading(title, 3)
        self.write_index_entries()

    def write_finalize(self):
        with open(str(self.output_filepath), "w") as outfile:
            minixml.write(outfile, self.document, indent=0, decl="<!DOCTYPE html>")

    def get_footnote_id(self, token):
        "Id for the footnote definition."
        return f"__footnote__{token.meta['textid']}_{token.meta['number']}"

    def get_footnote_href(self, token):
        "Href to the footnote definition."
        return f"#{self.get_footnote_id(token)}"

    def get_ref_href(self, id, text):
        "Href to the reference in the text."
        return f"#{self.get_ref_id(id)}"

    def get_reference_href(self, token):
        "Href to the reference."
        return f"#{self.get_reference_id(token.meta['id'])}"

    def get_index_href(self, canonical):
        "Href to the index entry."
        return f"#{self.get_index_id(canonical)}"

    def get_indexed_href(self, canonical, text):
        "Href to the indexed term in the text."
        return f"#{self.get_indexed_id(canonical)}"
