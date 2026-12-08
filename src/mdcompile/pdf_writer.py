"Write PDF."

import datetime as dt
import io

import reportlab
import reportlab.rl_config
from reportlab.lib.styles import *
from reportlab.platypus import *
from reportlab.platypus.doctemplate import LayoutError
from reportlab.platypus.tables import *
from reportlab.platypus.tableofcontents import TableOfContents

from . import __version__
from . import constants
from . import utils
from .writer import Writer


class PdfWriter(Writer):
    "Write PDF."

    def write_initialize(self, output_filepath):
        "Set up the the PDF document."
        self.output_filepath = output_filepath.with_suffix(".pdf")

        self.stylesheet = getSampleStyleSheet()
        # self.stylesheet.list()  # To see which are predefined.

        # These modifications will affect subsquent styles inheriting from Normal.
        self.stylesheet["Normal"].fontName = "Helvetica"
        self.stylesheet["Normal"].fontSize = 12
        self.stylesheet["Normal"].leading = 17

        self.stylesheet["Title"].fontSize = 24
        self.stylesheet["Title"].leading = 30
        self.stylesheet["Title"].alignment = 0  # Left
        self.stylesheet["Title"].spaceAfter = 15

        self.stylesheet["Code"].fontName = "Courier"
        self.stylesheet["Code"].fontSize = 11
        self.stylesheet["Code"].leading = 12
        self.stylesheet["Code"].leftIndent = 20
        self.stylesheet["Code"].spaceBefore = 15
        self.stylesheet["Code"].spaceAfter = 15

        self.stylesheet["OrderedList"].fontName = "Helvetica"
        self.stylesheet["OrderedList"].fontSize = 12
        self.stylesheet["OrderedList"].bulletFormat = "%s. "
        self.stylesheet["UnorderedList"].fontName = "Helvetica"
        self.stylesheet["UnorderedList"].fontSize = 12
        self.stylesheet["UnorderedList"].bulletType = "bullet"
        self.stylesheet["UnorderedList"].bulletFont = 12

        self.stylesheet.add(
            ParagraphStyle(
                name="Index",
                parent=self.stylesheet["Normal"],
                spaceBefore=6,
                leftIndent=10,
                firstLineIndent=-10,
            )
        )
        self.stylesheet.add(
            ParagraphStyle(
                name="Quote",
                parent=self.stylesheet["Normal"],
                fontName="Times-Roman",
                fontSize=14,
                leading=16,
                spaceBefore=6,
                leftIndent=28,
                rightIndent=28,
            )
        )
        self.stylesheet.add(
            ParagraphStyle(
                name="Footnote",
                parent=self.stylesheet["Normal"],
                spaceBefore=6,
                leftIndent=10,
                firstLineIndent=-10,
            )
        )
        self.stylesheet.add(
            ParagraphStyle(
                name="Footnote subsequent",
                parent=self.stylesheet["Footnote"],
                firstLineIndent=0,
            )
        )
        self.stylesheet.add(
            ParagraphStyle(
                name="Reference",
                parent=self.stylesheet["Normal"],
                spaceBefore=7,
            )
        )

        # Placed here to avoid affecting previously defined styles.
        self.stylesheet["Normal"].spaceBefore = 6
        self.stylesheet["Normal"].spaceAfter = 6

        # Initial values.
        self.toc = None
        self.flowables = []

    def write_heading(self, heading, level):
        "Write heading at the specified level."
        level = min(level, constants.MAX_LEVEL)
        self.flowables.append(
            Paragraph(heading, style=self.stylesheet[f"Heading{level}"])
        )

    def write_title_page(self):
        "Write the title page. When no subtexts, this is all content except references."
        # No page break!
        self.flowables.append(
            Paragraph(self.text.title, style=self.stylesheet["Title"])
        )
        self.flowables.append(HRFlowable(width="100%", color="black", spaceAfter=20))
        if self.text.subtitle:
            self.write_heading(self.text.subtitle, 1)

        for author in self.text.authors:
            self.write_heading(", ".join(self.text.authors), 2)

        if rights := self.text.frontmatter.get("rights"):
            self.flowables.append(Paragraph(rights, style=self.stylesheet["Normal"]))

        self.flowables.append(
            Paragraph(
                f'{self.tx("Last modification")}: {utils.timeformat(self.text.modified)}',
                style=self.stylesheet["Italic"],
            )
        )
        self.flowables.append(Spacer(0, 20))

        self.write_text_tokens(self.text)

        if self.footnotes_location != constants.FOOTNOTES_BOOK and self.text.footnotes:
            self.flowables.append(
                HRFlowable(width="60%", color="lightgrey", spaceBefore=30)
            )
            self.flowables.append(
                Paragraph(self.tx("Footnotes"), style=self.stylesheet["Heading4"])
            )
            self.write_footnotes(self.text)

    def write_toc(self):
        "Write the table of contents. For PDF, setting up the predefined TOC handling."
        self.flowables.append(NotAtTopPageBreak())
        self.flowables.append(
            Paragraph(self.tx("Contents"), style=self.stylesheet["Heading1"])
        )
        # Define the TOC level styles.
        toc_level_styles = []
        for level in range(0, self.text.depth):
            toc_level_styles.append(
                ParagraphStyle(
                    name=f"TOC level {level}",
                    fontName="Helvetica",
                    fontSize=10,
                    leading=11,
                    firstLineIndent=15 * level,
                )
            )
        self.toc = TableOfContents(
            dotsMinLevel=-1,
            levelStyles=toc_level_styles,
            notifyKind="TOCEntry",
        )
        self.flowables.append(self.toc)

    def write_text_initialize(self, text):
        "Set up for the next text."
        self.flowables.append(NotAtTopPageBreak())
        self.flowables.append(
            TocMarker(text.level - 1, text.ordinal_title, text.identifier)
        )

    def write_footnotes_chapter(self, text):
        "Write out footnotes for the chapter, if that mode and any footnotes."
        if not text.footnotes:
            return
        if not self.footnotes_location == constants.FOOTNOTES_CHAPTER:
            return
        self.flowables.append(NotAtTopPageBreak())
        title = self.tx("Footnotes")
        self.flowables.append(TocMarker(1, title, f"footnotes_{text.identifier}"))
        self.flowables.append(Paragraph(title, style=self.stylesheet["Heading1"]))
        self.write_footnotes(text)

    def write_footnotes_book(self):
        "Write out footnotes for the book, if that mode and any footnotes."
        if not self.text.footnotes:
            return
        if not self.footnotes_location == constants.FOOTNOTES_BOOK:
            return
        self.flowables.append(NotAtTopPageBreak())
        title = self.tx("Footnotes")
        self.flowables.append(TocMarker(0, title, "footnotes"))
        self.flowables.append(Paragraph(title, style=self.stylesheet["Heading1"]))
        self.write_footnotes(self.text)

    def write_references(self):
        "Write the references section."
        assert self.referenced
        title = self.tx("References")
        if self.text.subtexts:  # Book; references in separate section.
            self.flowables.append(NotAtTopPageBreak())
            self.flowables.append(TocMarker(0, title, "references"))
            self.flowables.append(Paragraph(title, style=self.stylesheet["Heading1"]))
        else:  # Essay; references after the text; no page break, no TOC.
            self.flowables.append(
                HRFlowable(width="60%", color="lightgrey", spaceBefore=30)
            )
            self.flowables.append(Paragraph(title, style=self.stylesheet["Heading4"]))
        for name, reference in sorted(self.referenced.items()):
            self.push("Reference")
            self.append(f'<a name="{self.get_reference_id(name)}"/>')

            # Authors.
            count = len(reference["authors"])
            for pos, author in enumerate(reference["authors"]):
                if pos > 0:
                    if pos == count - 1:
                        self.append(" & ")
                    else:
                        self.append(", ")
                self.append(author)
            self.append(". ")

            # Original publication year.
            self.append(reference["year"])
            self.append(". ")

            # Title and bibliographic data according to publication type.
            try:
                method = getattr(self, f"write_reference_{reference['type']}")
            except AttributeError:
                raise ValueError(f"unknown reference type {reference['type']}")
            else:
                method(reference)
            self.append(".")

            # External link.
            if url := reference.get("url"):
                self.append(f' <a href="{url}" underline="1" color="blue">{url}</a>')

            # Cross-references to other databases.
            for key, (label, template) in constants.EXTERNAL_LINKS.items():
                try:
                    value = reference[key]
                    text = f"{label}:{value}"
                    url = template.format(value=value)
                    self.append(
                        f' <a href="{url}" underline="1" color="blue">{text}</a>'
                    )
                except KeyError:
                    pass

            # Texts in which reference is used.
            if self.reference_usage:
                for text in reference["texts"]:
                    self.append("<br/>&nbsp;&nbsp;&nbsp;")
                    self.append(
                        f'<a href="#{text.identifier}">{text.ordinal_title}</a>'
                    )
            self.pop()

    def write_reference_article(self, reference):
        "Write data for reference of type 'article'."
        self.append(reference["title"].rstrip("."))
        self.append(".")
        if journal := reference.get("journal"):
            self.append(f" <em>{journal}</em>")
        if volume := reference.get("volume"):
            self.append(f" <em>{volume}</em>")
        if issue := reference.get("number"):
            self.append(f" ({issue})")
        if pages := reference.get("pages"):
            self.append(", ")
            self.append(pages.replace("--", "-"))

    def write_reference_book(self, reference):
        "Write data for reference of type 'book'."
        self.append(f"<em>{reference['title'].rstrip('.')}</em>,")
        if publisher := reference.get("publisher"):
            self.append(" ")
            self.append(publisher)
        if published := reference.get("published"):
            published = published.split("-")[0]
            if published != reference.get("year"):
                self.append(" ")
                self.append(published)

    def write_reference_post(self, reference):
        "Write data for reference of type 'post'."
        self.append(f"{reference['title'].rstrip('.')}.")
        if published := reference.get("published"):
            self.append(f" {self.tx('published')} {published}")
        if href := reference.get("href"):
            self.append(f' <a href="{href}" underline="1" color="blue">{href}</a>')
            if accessed := reference.get("accessed"):
                self.append(f" ({self.tx('accessed')} {accessed})")

    def write_index(self):
        "Write the index section. Only for book."
        assert self.indexed
        self.flowables.append(NotAtTopPageBreak())
        title = self.tx("Index")
        self.flowables.append(TocMarker(0, title, "index"))
        self.flowables.append(Paragraph(title, style=self.stylesheet["Heading1"]))

        items = sorted(self.indexed.items(), key=lambda i: i[0].casefold())
        for canonical, texts in items:
            self.push("Index")
            self.append(f'<a name="{self.get_index_id(canonical)}"/>{canonical}')
            for text in texts:
                self.append("<br/>")
                self.append(f'<a href="#{text.identifier}">{text.ordinal_title}</a>')
            self.pop()

    def write_finalize(self):
        "Write the PDF contents to file."
        with open(str(self.output_filepath), "wb") as outfile:
            props = dict(
                title=self.text.title,
                author=", ".join(self.text.authors),
                language=self.text.language,
                subject=self.text.frontmatter.get("subject"),
                creator=f"mdcompile {__version__}",
                date=self.text.modified,
            )
            if self.toc:
                document = TocDocTemplate(outfile, toc_level=self.text.depth, **props)
                document.multiBuild(self.flowables, onLaterPages=self.write_page_number)
            else:
                document = SimpleDocTemplate(outfile, **props)
                document.build(self.flowables, onLaterPages=self.write_page_number)

    def write_page_number(self, canvas, doc):
        "Write page number onto the current canvas."
        width, height = reportlab.rl_config.defaultPageSize
        canvas.saveState()
        canvas.setFont("Helvetica", 10)
        canvas.drawString(width - 84, height - 56, str(doc.page))
        canvas.restoreState()

    def write_text_tokens(self, text):
        "Process the tokens of the text."
        self.current_footnote = None
        self.within_quote = False
        self.stack = []
        self.list_stack = []
        for token in text.tokens:
            self.render(token, level=text.level + 2)

    def render_heading_open(self, token):
        level = min(self.level + int(token.tag[1]), constants.MAX_LEVEL)
        self.push(f"Heading{level}")

    def render_heading_close(self, token):
        self.pop()

    def render_paragraph_open(self, token):
        self.push()
        if fn := self.current_footnote:
            if not fn.get("started"):
                self.append(f'<a name="{self.get_footnote_id(token)}"/>')
                self.append(
                    f'<a href="{self.get_footnote_href(token)}" underline="1" color="black"><strong>{fn["ref"].meta["number"]}.</strong></a> '
                )

        # Prepend paragraph number.
        if self.paragraph_number is not None:
            self.paragraph_number += 1
            self.append(
                f'<font face="courier" bgcolor="yellow">{self.paragraph_number} </font>'
            )

    def render_paragraph_close(self, token):
        # Set the style of the paragraph.
        if self.within_quote:
            self.pop(stylename="Quote")
        elif fn := self.current_footnote:
            if fn.get("started"):  # Continuing footnote definition.
                self.pop(stylename="Footnote subsequent")
            else:  # Starting footnote definition.
                self.pop(stylename="Footnote")
                fn["started"] = True  # This is cleaned up in 'Writer.write_footnotes'.
        else:
            self.pop()

    def render_text(self, token):
        self.append(token.content)

    def render_softbreak(self, token):
        self.append(" ")

    def render_hardbreak(self, token):
        self.append("<br/>")

    def render_code_inline(self, token):
        self.append(f'<font face="Courier">{token.content}</font>')

    def render_em_open(self, token):
        self.append("<em>")

    def render_em_close(self, token):
        self.append("</em>")

    def render_strong_open(self, token):
        self.append("<strong>")

    def render_strong_close(self, token):
        self.append("</strong>")

    def render_sub_open(self, token):
        self.append("<sub>")

    def render_sub_close(self, token):
        self.append("</sub>")

    def render_sup_open(self, token):
        self.append("<sup>")

    def render_sup_close(self, token):
        self.append("</sup>")

    def render_hr(self, token):
        self.flowables.append(
            HRFlowable(
                width="60%",
                color="black",
                spaceBefore=15,
                spaceAfter=20,
            )
        )

    def render_link_open(self, token):
        self.append(f'<a href="{token.attrs["href"]}" underline="1" color="blue">')

    def render_link_close(self, token):
        self.append("</a>")

    def render_bullet_list_open(self, token):
        self.list_stack.append([])

    def render_bullet_list_close(self, token):
        flowable = ListFlowable(
            self.list_stack.pop(), style=self.stylesheet["UnorderedList"]
        )
        if self.list_stack:
            self.list_stack[-1].append(flowable)
        else:
            self.flowables.append(flowable)

    def render_ordered_list_open(self, token):
        self.list_stack.append([])

    def render_ordered_list_close(self, token):
        flowable = ListFlowable(
            self.list_stack.pop(), style=self.stylesheet["OrderedList"]
        )
        if self.list_stack:
            self.list_stack[-1].append(flowable)
        else:
            self.flowables.append(flowable)

    def render_list_item_open(self, token):
        self.list_stack.append([])

    def render_list_item_close(self, token):
        self.list_stack[-1].append(ListItem(self.list_stack.pop()))

    def render_blockquote_open(self, token):
        self.push("Quote")
        self.within_quote = True

    def render_blockquote_close(self, token):
        self.within_quote = False
        self.pop()

    def render_code_block(self, token):
        self.flowables.append(
            Preformatted(token.content, style=self.stylesheet["Code"])
        )

    def render_fence(self, token):
        self.flowables.append(
            Preformatted(token.content, style=self.stylesheet["Code"])
        )

    def render_footnote_ref(self, token):
        self.append(
            f'<strong><sup><a href="{self.get_footnote_href(token)}" underline="1" color="black">{token.meta["number"]}</a></sup></strong>'
        )

    def render_footnote_anchor(self, token):
        pass

    def render_reference(self, token):
        key = token.meta["key"]
        if reference := self.referenced.get(key):
            self.append(
                f'<a href="{self.get_reference_href(token)}" underline="1" color="black">{key}</a>'
            )
            if self.reference_title:
                self.append(f": <em>{reference['title']}</em>")
        else:
            self.append(key)

    def render_index(self, token):
        if canonical := token.meta.get("canonical"):
            # There is an index, since it is a book.
            self.append(
                f'<a href="{self.get_index_href(canonical)}" underline="1" color="black">{token.content}</a>'
            )
        else:
            # No index, since it is an essay.
            self.append(token.content)

    def push(self, stylename="Normal", preformatted=False):
        "Push new container for text in a paragraph onto the stack."
        self.stack.append(([], stylename, preformatted))

    def pop(self, stylename=None, preformatted=None, add=True):
        "Write out the paragraph containing the saved-up text."
        popped = self.stack.pop()
        parts = popped[0]
        if stylename is None:
            stylename = popped[1]
        if preformatted is None:
            preformatted = popped[2]
        text = "".join(parts)
        if self.list_stack:
            if preformatted:
                self.list_stack[-1].append(
                    Preformatted(text, style=self.stylesheet[stylename])
                )
            else:
                self.list_stack[-1].append(
                    Paragraph(text, style=self.stylesheet[stylename])
                )
        elif add:
            if preformatted:
                self.flowables.append(
                    Preformatted(text, style=self.stylesheet[stylename])
                )
            else:
                self.flowables.append(Paragraph(text, style=self.stylesheet[stylename]))
        else:
            return Paragraph(text, style=self.stylesheet[stylename])

    def append(self, text):
        "Append text to the container on top of the stack."
        self.stack[-1][0].append(text)

    def get_footnote_id(self, token):
        "Id for the footnote definition."
        return f"__footnote__{token.meta['textid']}_{token.meta['number']}"

    def get_footnote_href(self, token):
        "Href to the footnote definition."
        return f"#{self.get_footnote_id(token)}"

    def get_ref_id(self, key):
        "Id for the reference in the text."
        return f"__ref__{self.get_reference_id(key)}"

    def get_ref_href(self, key, text):
        "Href to the reference in the text."
        return f"#{self.get_ref_id(key)}"

    def get_reference_id(self, key):
        "Id for the reference."
        return f"__reference__{utils.safe(key)}"

    def get_reference_href(self, token):
        "Href to the reference."
        return f"#{self.get_reference_id(token.meta['key'])}"

    def get_index_id(self, canonical):
        "Id for the index entry."
        return f"__index__{utils.safe(canonical)}"

    def get_index_href(self, canonical):
        "Href to the index entry."
        return f"#{self.get_index_id(canonical)}"

    def get_indexed_href(self, canonical, text):
        "Href to the indexed term in the text."
        return f"#{self.get_indexed_id(canonical)}"


class TocDocTemplate(SimpleDocTemplate):
    "Subclass for creating a table of contents."

    def afterFlowable(self, flowable):
        if not isinstance(flowable, TocMarker):
            return
        self.canv.bookmarkPage(flowable.toc_anchor)
        self.notify(
            "TOCEntry",
            (flowable.toc_level, flowable.toc_text, self.page, flowable.toc_anchor),
        )


class TocMarker(NullDraw):
    "Marker for TOC entry."

    def __init__(self, toc_level, toc_text, toc_anchor):
        super().__init__()
        self.toc_level = toc_level
        self.toc_text = toc_text
        self.toc_anchor = toc_anchor
