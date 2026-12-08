"Write DOCX."

import datetime as dt
import os

import docx
import docx.oxml
import docx.shared
import docx.styles.style
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_COLOR_INDEX

from . import __version__
from . import constants
from . import utils
from .writer import Writer

EM_DASH = "\u2014"

# Hopefully these are available universally?
SANS_FONT = "Arial"
SERIF_FONT = "Times New Roman"
MONOSPACE_FONT = "Courier New"


class DocxWriter(Writer):
    "Write DOCX."

    def write_initialize(self, output_filepath):
        "Set up the the DOCX document."
        self.output_filepath = output_filepath.with_suffix(".docx")

        self.doc = docx.Document()

        # # List available styles
        # ic(list(self.doc.styles))

        # Set the default document-wide language.
        # From https://stackoverflow.com/questions/36967416/how-can-i-set-the-language-in-text-with-python-docx
        styles_element = self.doc.styles.element
        rpr_default = styles_element.xpath("./w:docDefaults/w:rPrDefault/w:rPr")[0]
        lang_default = rpr_default.xpath("w:lang")[0]
        lang_default.set(docx.oxml.shared.qn("w:val"), self.text.language)

        # Set to A4 page size. XXX Allow alternatives.
        section = self.doc.sections[0]
        section.page_height = docx.shared.Mm(297)
        section.page_width = docx.shared.Mm(210)
        section.left_margin = docx.shared.Mm(25.4)
        section.right_margin = docx.shared.Mm(25.4)
        section.top_margin = docx.shared.Mm(25.4)
        section.bottom_margin = docx.shared.Mm(25.4)
        section.header_distance = docx.shared.Mm(12.7)
        section.footer_distance = docx.shared.Mm(12.7)

        # Create or modify styles to be used in the DOCX document.
        style = self.doc.styles.add_style("Title 0", WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = self.doc.styles["Title"]
        style.font.name = SANS_FONT
        style.font.size = docx.shared.Pt(28)
        style.font.color.rgb = docx.shared.RGBColor(0, 0, 0)

        # Number of items in list: MAX_LEVEL
        for level, font_size in enumerate([22, 19, 16, 14, 13, 12], start=1):
            style = self.doc.styles.add_style(f"Title {level}", WD_STYLE_TYPE.PARAGRAPH)
            style.base_style = self.doc.styles[f"Heading {level}"]
            style.font.name = SANS_FONT
            style.font.size = docx.shared.Pt(font_size)
            style.font.bold = True
            style.font.italic = False
            style.paragraph_format.space_before = docx.shared.Pt(
                5 * (constants.MAX_LEVEL + 1 - level)
            )
            style.paragraph_format.space_after = docx.shared.Pt(
                3 * (constants.MAX_LEVEL + 1 - level)
            )
            style.paragraph_format.line_spacing = 1
            style.font.color.rgb = docx.shared.RGBColor(0, 0, 0)

        style = self.doc.styles["Normal"]
        style.font.name = SANS_FONT
        style.font.size = docx.shared.Pt(12)
        style.paragraph_format.line_spacing = docx.shared.Pt(17)

        # "Body Text": Table-of-contents (TOC) entries and index pages.
        style = self.doc.styles["Body Text"]
        style.paragraph_format.space_before = docx.shared.Pt(0)
        style.paragraph_format.space_after = docx.shared.Pt(0)

        style = self.doc.styles["Quote"]
        style.font.name = SERIF_FONT
        style.paragraph_format.left_indent = docx.shared.Pt(20)
        style.paragraph_format.right_indent = docx.shared.Pt(20)
        style.font.size = docx.shared.Pt(14)

        style = self.doc.styles.add_style("Code", WD_STYLE_TYPE.PARAGRAPH)
        style.font.name = MONOSPACE_FONT
        style.font.size = docx.shared.Pt(14)
        style.paragraph_format.line_spacing = docx.shared.Pt(14)
        style.paragraph_format.left_indent = docx.shared.Pt(20)

        # Dublin core metadata.
        self.doc.core_properties.title = self.text.title
        self.doc.core_properties.author = ", ".join(self.text.authors)
        self.doc.core_properties.language = self.text.language
        self.doc.core_properties.subject = self.text.frontmatter.get("subject")
        self.doc.core_properties.contributor = f"mdcompile {__version__}"
        self.doc.core_properties.category = "book" if self.text.subtexts else "essay"
        self.doc.core_properties.date = self.text.modified

        # Display page number in the DOCX header on each page.
        # https://stackoverflow.com/questions/56658872/add-page-number-using-python-docx
        paragraph = self.doc.sections[-1].header.paragraphs[0]
        paragraph.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.RIGHT
        run = paragraph.add_run()
        fldChar1 = docx.oxml.OxmlElement("w:fldChar")
        fldChar1.set(docx.oxml.ns.qn("w:fldCharType"), "begin")
        instrText = docx.oxml.OxmlElement("w:instrText")
        instrText.set(docx.oxml.ns.qn("xml:space"), "preserve")
        instrText.text = "PAGE"
        fldChar2 = docx.oxml.OxmlElement("w:fldChar")
        fldChar2.set(docx.oxml.ns.qn("w:fldCharType"), "end")
        run._r.append(fldChar1)
        run._r.append(instrText)
        run._r.append(fldChar2)

    def write_title_page(self):
        "Write the title page. If no subtexts, this is all content except references."
        paragraph = self.doc.add_paragraph(style="Title 0")
        paragraph.add_run(self.text.title)
        if self.text.subtitle:
            paragraph = self.doc.add_paragraph(style="Title 1")
            paragraph.add_run(self.text.subtitle)

        # Split authors into runs to allow line break between them.
        paragraph = self.doc.add_paragraph(style="Title 2")
        for author in self.text.authors:
            paragraph.add_run(author)
            if author != self.text.authors[-1]:
                paragraph.add_run(", ")

        paragraph = self.doc.add_paragraph(style="Normal")
        if rights := self.text.frontmatter.get("rights"):
            paragraph.add_run(rights)

        paragraph = self.doc.add_paragraph(style="Normal")
        paragraph.add_run(
            f'{self.tx("Last modification")}: {utils.timeformat(self.text.modified)}'
        ).font.italic = True

        paragraph.paragraph_format.space_after = docx.shared.Pt(30)
        self.write_text_tokens(self.text)

        self.current_paragraph.paragraph_format.space_after = docx.shared.Pt(30)
        if self.footnotes_location != constants.FOOTNOTES_BOOK and self.text.footnotes:
            self.render_hr(None, space_before=40)
            paragraph = self.doc.add_paragraph(style="Title 4")
            paragraph.add_run(self.tx("Footnotes"))
            self.write_footnotes(self.text)

    def write_heading(self, heading, level):
        "Write heading at the specified level."
        level = min(level, constants.MAX_LEVEL)
        paragraph = self.doc.add_paragraph(style=f"Title {level}")
        paragraph.add_run(heading)

    def write_toc(self):
        """Write the table of contents for the book.
        The DOCX format does not allow determining the page numbers before printing.
        """
        self.doc.add_page_break()
        paragraph = self.doc.add_paragraph(style="Title 1")
        paragraph.add_run(self.tx("Contents"))
        previous_chapter_footnotes = False
        for text in list(self.text)[1:]:  # Skip the main text file.
            if text.level == 1 and previous_chapter_footnotes:
                paragraph = self.doc.add_paragraph(style="Body Text")
                paragraph.paragraph_format.left_indent = docx.shared.Pt(15)
                paragraph.add_run(self.tx("Footnotes"))
                previous_chapter_footnotes = False
            paragraph = self.doc.add_paragraph(style="Body Text")
            paragraph.paragraph_format.first_line_indent = -docx.shared.Pt(15)
            paragraph.paragraph_format.left_indent = docx.shared.Pt(15 * text.level)
            paragraph.add_run(text.ordinal_title)
            if (
                self.footnotes_location == constants.FOOTNOTES_CHAPTER
                and text.level == 1
                and text.footnotes
            ):
                previous_chapter_footnotes = True
        else:
            if previous_chapter_footnotes:
                paragraph = self.doc.add_paragraph(style="Body Text")
                paragraph.paragraph_format.left_indent = docx.shared.Pt(15)
                paragraph.add_run(self.tx("Footnotes"))

        # Write TOC entries for book footnotes, references and index, if any such.
        if self.text.footnotes and self.footnotes_location == constants.FOOTNOTES_BOOK:
            self.doc.add_paragraph(self.tx("Footnotes"), style="Body Text")
        if self.referenced:
            self.doc.add_paragraph(self.tx("References"), style="Body Text")
        if self.indexed:
            self.doc.add_paragraph(self.tx("Index"), style="Body Text")

    def write_text_initialize(self, text):
        "Set up for the next text."
        super().write_text_initialize(text)
        self.doc.add_page_break()

    def write_text_tokens(self, text):
        "Process the tokens of the text."
        self.current_footnote = None
        self.list_stack = []
        self.style_stack = ["Normal"]
        self.bold = False
        self.italic = False
        self.subscript = False
        self.superscript = False
        self.link_text = None
        for token in text.tokens:
            if self.link_text is None:  # The standard state; just process the token.
                self.render(token, level=text.level + 2)
            elif token.type == "link_close":  # Process this as usual to finalize link.
                self.render(token)
            elif token.content:  # Within link definition.
                self.link_text.append(token.content)
            else:  # Ignore all other tokens while in link definition.
                pass

    def write_footnotes_chapter(self, text):
        "Write out footnotes for the chapter, if that mode and any footnotes."
        if not text.footnotes:
            return
        if not self.footnotes_location == constants.FOOTNOTES_CHAPTER:
            return
        self.doc.add_page_break()
        paragraph = self.doc.add_paragraph(style="Title 3")
        paragraph.add_run(self.tx("Footnotes"))
        self.write_footnotes(text)

    def write_footnotes_book(self):
        "Write out footnotes for the book, if that mode and any footnotes."
        if not self.text.footnotes:
            return
        if not self.footnotes_location == constants.FOOTNOTES_BOOK:
            return
        self.doc.add_page_break()
        paragraph = self.doc.add_paragraph(style="Title 1")
        paragraph.add_run(self.tx("Footnotes"))
        self.write_footnotes(self.text)

    def write_references(self):
        "Write the references section."
        assert self.referenced
        if self.text.subtexts:  # Book; references in separate section.
            self.doc.add_page_break()
            paragraph = self.doc.add_paragraph(style="Title 1")
        else:  # Essay; references after the text; no page break.
            self.render_hr(None, space_before=40)
            paragraph = self.doc.add_paragraph(style="Title 4")
        paragraph.add_run(self.tx("References"))
        for name, reference in sorted(self.referenced.items()):
            paragraph = self.doc.add_paragraph()

            # Authors.
            count = len(reference["authors"])
            for pos, author in enumerate(reference["authors"]):
                if pos > 0:
                    if pos == count - 1:
                        paragraph.add_run(" & ")
                    else:
                        paragraph.add_run(", ")
                paragraph.add_run(author)
            paragraph.add_run(". ")

            # Original publication year.
            paragraph.add_run(f"{reference['year']}.")

            # Title and bibliographic data according to publication type.
            try:
                method = getattr(self, f"write_reference_{reference['type']}")
            except AttributeError:
                raise ValueError(f"unknown reference type {reference['type']}")
            else:
                method(paragraph, reference)
            paragraph.add_run(".")

            # External link.
            if url := reference.get("url"):
                paragraph.add_run(" ")
                self.add_hyperlink(paragraph, url, url)

            # Cross-references to other databases.
            for key, (label, template) in constants.EXTERNAL_LINKS.items():
                try:
                    value = reference[key]
                    url = template.format(value=value)
                    paragraph.add_run(" ")
                    self.add_hyperlink(paragraph, url, f"{label}:{value}")
                except KeyError:
                    pass

            # Texts in which reference is used.
            if self.reference_usage:
                for text in reference["texts"]:
                    paragraph.add_run("\n   ")
                    paragraph.add_run(text.ordinal_title)

    def write_reference_article(self, paragraph, reference):
        paragraph.add_run(reference["title"].rstrip("."))
        paragraph.add_run(".")
        if journal := reference.get("journal"):
            paragraph.add_run(" ")
            paragraph.add_run(journal).font.italic = True
        if volume := reference.get("volume"):
            paragraph.add_run(" ")
            paragraph.add_run(volume).font.italic = True
        if issue := reference.get("number"):
            paragraph.add_run(f" ({issue})")
        if pages := reference.get("pages"):
            paragraph.add_run(", ")
            paragraph.add_run(pages.replace("--", "-"))

    def write_reference_book(self, paragraph, reference):
        paragraph.add_run(reference["title"].rstrip(".")).font.italic = True
        paragraph.add_run(".")
        if publisher := reference.get("publisher"):
            paragraph.add_run(" ")
            paragraph.add_run(publisher)
        if published := reference.get("published"):
            published = published.split("-")[0]
            if published != reference.get("year"):
                paragraph.add_run(" ")
                paragraph.add_run(published)

    def write_reference_post(self, paragraph, reference):
        "Write reference which is a URL to a website."
        paragraph.add_run(reference["title"].rstrip(".")).font.italic = True
        if href := reference.get("href"):
            paragraph.add_run(". ")
            self.add_hyperlink(paragraph, href, href)
            if accessed := reference.get("accessed"):
                paragraph.add_run(f" ({self.tx('accessed')} {accessed})")

    def write_index(self):
        "Write the index section. Only for book."
        assert self.indexed
        self.doc.add_page_break()
        paragraph = self.doc.add_paragraph(style="Title 1")
        paragraph.add_run(self.tx("Index"))

        items = sorted(self.indexed.items(), key=lambda i: i[0].casefold())
        for canonical, texts in items:
            paragraph = self.doc.add_paragraph(canonical, style="Body Text")
            paragraph.paragraph_format.keep_with_next = True
            texts = sorted(texts, key=lambda t: t.ordinal)
            for text in texts:
                paragraph = self.doc.add_paragraph(
                    text.ordinal_title, style="Body Text"
                )
                paragraph.paragraph_format.left_indent = docx.shared.Pt(15)
                if text is not texts[:-1]:
                    paragraph.paragraph_format.keep_with_next = True
            paragraph.paragraph_format.space_after = docx.shared.Pt(8)

    def write_finalize(self):
        "Write the DOCX contents to file."
        self.doc.save(str(self.output_filepath))

    def render_heading_open(self, token):
        level = min(self.level + int(token.tag[1]), constants.MAX_LEVEL)
        self.current_paragraph = self.doc.add_paragraph(style=f"Title {level}")

    def render_heading_close(self, token):
        pass

    def render_paragraph_open(self, token):
        self.current_paragraph = self.doc.add_paragraph()

        # When part of a footnote.
        if fn := self.current_footnote:
            self.current_paragraph.paragraph_format.left_indent = docx.shared.Pt(15)
            self.current_paragraph.paragraph_format.first_line_indent = docx.shared.Pt(
                -15
            )
            if not fn.get("started"):
                run = self.current_paragraph.add_run(f"{fn['ref'].meta['number']}. ")
                run.font.bold = True
                fn["started"] = True  # This is cleaned up in 'Writer.write_footnotes'.

        # Handle list special case.
        if self.list_stack:
            data = self.list_stack[-1]
            levels = min(3, data["levels"])  # Max list levels in predef list styles.
            if data["first_paragraph"]:
                if data["ordered"]:
                    if levels == 1:
                        style = self.doc.styles["List Number"]
                    else:
                        style = self.doc.styles[f"List Number {levels}"]
                else:
                    if levels == 1:
                        style = self.doc.styles["List Bullet"]
                    else:
                        style = self.doc.styles[f"List Bullet {levels}"]
            else:
                if levels == 1:
                    style = self.doc.styles["List Continue"]
                else:
                    style = self.doc.styles[f"List Continue {levels}"]
            data["first_paragraph"] = False
            self.current_paragraph.style = style
        else:
            self.current_paragraph.style = self.style_stack[-1]

        # Prepend paragraph number.
        if self.paragraph_number is not None:
            self.paragraph_number += 1
            run = self.current_paragraph.add_run(f"{self.paragraph_number} ")
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW

    def render_paragraph_close(self, token):
        pass

    def render_text(self, token):
        run = self.current_paragraph.add_run(token.content)
        if self.bold:
            run.font.bold = True
        if self.italic:
            run.font.italic = True
        if self.subscript:
            run.font.subscript = True
        if self.superscript:
            run.font.superscript = True

    def render_softbreak(self, token):
        self.current_paragraph.add_run(" ")

    def render_hardbreak(self, token):
        self.current_paragraph.add_run("\n")

    def render_code_inline(self, token):
        run = self.current_paragraph.add_run(token.content)
        run.font.name = MONOSPACE_FONT
        run.font.size = docx.shared.Pt(14)
        # run.style = self.doc.styles["Macro Text Char"]

    def render_em_open(self, token):
        self.italic = True

    def render_em_close(self, token):
        self.italic = False

    def render_strong_open(self, token):
        self.bold = True

    def render_strong_close(self, token):
        self.bold = False

    def render_sub_open(self, token):
        self.subscript = True

    def render_sub_close(self, token):
        self.subscript = False

    def render_sup_open(self, token):
        self.superscript = True

    def render_sup_close(self, token):
        self.superscript = False

    def render_hr(self, token, space_before=None):
        paragraph = self.doc.add_paragraph(EM_DASH * 20)
        paragraph.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
        if space_before:
            paragraph.paragraph_format.space_before = docx.shared.Pt(space_before)

    def render_link_open(self, token):
        self.link_href = token.attrs["href"]
        self.link_text = []

    def render_link_close(self, token):
        self.add_hyperlink(
            self.current_paragraph, self.link_href, "".join(self.link_text)
        )
        self.link_text = None

    def render_bullet_list_open(self, token):
        self.list_stack.append(dict(ordered=False, levels=len(self.list_stack) + 1))

    def render_bullet_list_close(self, token):
        self.list_stack.pop()

    def render_ordered_list_open(self, token):
        self.list_stack.append(dict(ordered=True, levels=len(self.list_stack) + 1))

    def render_ordered_list_close(self, token):
        self.list_stack.pop()

    def render_list_item_open(self, token):
        self.list_stack[-1]["first_paragraph"] = True

    def render_list_item_close(self, token):
        pass

    def render_blockquote_open(self, token):
        self.style_stack.append("Quote")

    def render_blockquote_close(self, token):
        self.style_stack.pop()

    def render_code_block(self, token):
        self.doc.add_paragraph(style="Code").add_run(token.content)

    def render_fence(self, token):
        self.doc.add_paragraph(style="Code").add_run(token.content)

    def render_footnote_ref(self, token):
        run = self.current_paragraph.add_run(str(token.meta["number"]))
        run.font.superscript = True
        run.font.bold = True
        run.font.underline = True

    def render_footnote_anchor(self, token):
        pass

    def render_reference(self, token):
        key = token.meta["key"]
        run = self.current_paragraph.add_run(key)
        if reference := self.referenced.get(key):
            if self.reference_title:
                self.current_paragraph.add_run(": ")
                run = self.current_paragraph.add_run(reference["title"])
                run.font.italic = True
        else:  # # Just output the key as-is.
            pass

    def render_index(self, token):
        run = self.current_paragraph.add_run(token.content)
        run.font.underline = True
        if self.bold:
            run.font.bold = True
        if self.italic:
            run.font.italic = True

    def add_hyperlink(self, paragraph, url, text):
        "Link to a web page."
        # https://github.com/python-openxml/python-docx/issues/610
        run = paragraph.add_run(text)
        # Gets access to the document.xml.rels file and gets a new relation id value
        part = paragraph.part
        r_id = part.relate_to(
            url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True
        )
        # Create the w:hyperlink tag and add needed values
        hyperlink = docx.oxml.shared.OxmlElement("w:hyperlink")
        hyperlink.set(docx.oxml.shared.qn("r:id"), r_id)
        hyperlink.append(run._r)
        paragraph._p.insert(len(paragraph.runs) + 2, hyperlink)
        run.font.color.rgb = docx.shared.RGBColor(65, 105, 225)
        run.font.underline = True
