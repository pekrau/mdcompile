"Abstract writer of book from compiled Markdown."

import pathlib

from . import constants


class Writer:
    "Abstract writer of book from compiled Markdown."

    def __init__(self, text, reflib, indexed):
        self.text = text
        self.reflib = reflib
        self.indexed = indexed

        # Get output parameters from text frontmatter.
        fm = self.text.frontmatter
        # Write out the reference title.
        self.reference_title = fm.get("reference-title", False)
        # Write paragraph number.
        if fm.get("paragraph-number", False):
            self.paragraph_number = 0  # Paragraph number.
        else:
            self.paragraph_number = None  # No paragraph number.

        # Book: Footnotes location and whether to write reference backlinks.
        if self.text.subtexts:
            self.footnotes_location = fm.get(
                "footnotes-location", constants.FOOTNOTES_TEXT
            )
            self.reference_backlinks = fm.get("reference-backlinks", False)

        # Essay: Footnotes location is always 'text', and skip reference backlinks.
        else:
            self.footnotes_location = constants.FOOTNOTES_TEXT
            self.reference_backlinks = False

        # Term translator.
        self.tx = Tx(self.text.language)

    def write(self, output_filepath):
        """Write the contents to a file.
        Return the filepath actually used.
        """
        self.write_initialize(pathlib.Path(output_filepath))

        if self.text.subtexts:  # There are subtexts: a book.
            self.write_title_page()
            self.write_toc()
            for text in self.text.subtexts:  # Write out chapter-wise.
                self.write_text(text)
                self.write_footnotes_chapter(text)
            self.write_footnotes_book()
            if self.reflib is not None and self.reflib.used_count > 0:
                self.write_references()
            if self.indexed:
                self.write_index()

        else:  # There are no subtexts; an essay.
            self.write_title_page()
            if self.reflib is not None and self.reflib.used_count > 0:
                self.write_references()
            # No index for essay.

        self.write_finalize()
        return self.output_filepath

    def write_initialize(self, output_filepath):
        "Set up the output document."
        raise NotImplemented

    def write_title_page(self):
        "Write the title page. If no subtexts, this is all content except references."
        raise NotImplemented

    def write_heading(self, heading, level):
        "Write heading at the specified level."
        raise NotImplemented

    def write_toc(self):
        "Write the table of contents."
        raise NotImplemented

    def write_text(self, text):
        "Write the contents of the text instance."
        self.write_text_initialize(text)
        self.write_heading(text.ordinal_title, text.level)
        if text.subtitle:
            self.write_heading(text.subtitle, text.level + 1)
        self.write_text_tokens(text)
        self.write_footnotes_text(text)
        self.write_text_finalize(text)
        for subtext in text.subtexts:
            self.write_text(subtext)

    def write_text_initialize(self, text):
        "Set up for the next text. To be redefined."

    def write_text_tokens(self, text):
        "Process the tokens of the text."
        self.current_footnote = None
        for token in text.tokens:
            self.render(token, level=text.level + 2)

    def write_text_finalize(self, text):
        "Wrap up for this text. To be redefined."
        pass

    def write_footnotes_text(self, text):
        "Write out footnotes for the text, if that mode."
        if not self.footnotes_location == constants.FOOTNOTES_TEXT:
            return
        if not text.footnotes:
            return
        self.write_heading(
            self.tx("Footnotes"), 3 if text is self.text else text.level + 3
        )
        self.write_footnotes(text)

    def write_footnotes_chapter(self, text):
        "Write out footnotes for the chapter, if that mode and any footnotes."
        raise NotImplemented

    def write_footnotes_book(self):
        "Write out footnotes for the book, if that mode and any footnotes."
        raise NotImplemented

    def write_footnotes(self, text):
        "Write the footnotes collected in the given text."
        for footnote in text.footnotes.values():
            self.current_footnote = footnote
            for token in footnote["tokens"]:
                self.render(token)
            # Clean up marker for footnote definition.
            try:
                del self.current_footnote["started"]
            except KeyError:
                pass
            self.current_footnote = None

    def write_references(self):
        "Write the references section, if any references."
        raise NotImplemented

    def write_index(self):
        "Write the index section. Only for book."
        raise NotImplemented

    def write_finalize(self):
        "Finalize the document and write to file. Return the filepath actually used."
        raise NotImplemented

    def render(self, token, level=None):
        """Render the Markdown parsed token.
        If level is not None, then initialize render at the given level.
        """
        if level is not None:
            self.level = level
        try:
            method = getattr(self, f"render_{token.type}")
        except AttributeError:
            raise KeyError(f"render could not handle token `{token.type}`")
        method(token)

    def render_heading_open(self, token):
        raise NotImplemented

    def render_heading_close(self, token):
        raise NotImplemented

    def render_paragraph_open(self, token):
        raise NotImplemented

    def render_paragraph_close(self, token):
        raise NotImplemented

    def render_text(self, token):
        raise NotImplemented

    def render_softbreak(self, token):
        raise NotImplemented

    def render_hardbreak(self, token):
        raise NotImplemented

    def render_code_inline(self, token):
        raise NotImplemented

    def render_em_open(self, token):
        raise NotImplemented

    def render_em_close(self, token):
        raise NotImplemented

    def render_strong_open(self, token):
        raise NotImplemented

    def render_strong_close(self, token):
        raise NotImplemented

    def render_sub_open(self, token):
        raise NotImplemented

    def render_sub_close(self, token):
        raise NotImplemented

    def render_sup_open(self, token):
        raise NotImplemented

    def render_sup_close(self, token):
        raise NotImplemented

    def render_hr(self, token):
        raise NotImplemented

    def render_link_open(self, token):
        raise NotImplemented

    def render_link_close(self, token):
        raise NotImplemented

    def render_bullet_list_open(self, token):
        raise NotImplemented

    def render_bullet_list_close(self, token):
        raise NotImplemented

    def render_ordered_list_open(self, token):
        raise NotImplemented

    def render_ordered_list_close(self, token):
        raise NotImplemented

    def render_list_item_open(self, token):
        raise NotImplemented

    def render_list_item_close(self, token):
        raise NotImplemented

    def render_blockquote_open(self, token):
        raise NotImplemented

    def render_blockquote_close(self, token):
        raise NotImplemented

    def render_code_block(self, token):
        raise NotImplemented

    def render_fence(self, token):
        raise NotImplemented

    def render_footnote_ref(self, token):
        raise NotImplemented

    def render_footnote_anchor(self, token):
        raise NotImplemented

    def render_reference(self, token):
        raise NotImplemented

    def render_index(self, token):
        raise NotImplemented


class Tx:
    "Translate fixed terms in the code."

    def __init__(self, language):
        self.language = language

    def __call__(self, term):
        try:
            return constants.LEXICON[self.language][term]
        except KeyError:
            return term
