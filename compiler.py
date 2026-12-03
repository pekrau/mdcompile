"Abstract compiler class."

import os
import pathlib

import constants
import text
import utils


class Compiler:
    "Abstract compiler class; to be inherited and elaborated."

    def __init__(self, text):
        self.text = text

        # Get output parameters from text frontmatter.
        fm = self.text.frontmatter
        # Write out the reference title.
        self.reference_title = fm.get("reference-title", False)
        # Write paragraph number.
        if fm.get("paragraph-number", False):
            self.paragraph_number = 0  # Paragraph number.
        else:
            self.paragraph_number = None  # No paragraph number.

        # Book; has subtexts.
        if self.text.subtexts:
            self.footnotes_location = fm.get(
                "footnotes-location", constants.FOOTNOTES_TEXT
            )
            self.reference_usage = fm.get("reference-usage", False)
        # Essay; one single Markdown source file.
        else:
            self.footnotes_location = constants.FOOTNOTES_TEXT
            self.reference_usage = False

        # Term translator.
        self.tx = Tx(self.text.language)

        # First pass: collect references, index terms and footnotes.
        self.referenced = {}  # Key: reference key, value: reference dict.
        missing_references = set()
        if not (path := self.text.frontmatter.get("reflib")):
            path = os.environ.get("REFLIB_DIR")
        if path:
            self.reflib = RefLib(path)
        else:
            self.reflib = {}
        self.index_terms = {}  # Key: canonical, value: set of texts.

        for text in self.text:
            footnotes = {}  # Key: label; value: definition dict.
            current_footnote = None
            footnote_block_pos = None

            for pos, token in enumerate(text.tokens):

                if current_footnote is not None:
                    current_footnote.append(token)

                match token.type:

                    case "reference":
                        key = token.meta["key"]
                        try:
                            reference = self.reflib[key]
                        except KeyError:
                            missing_references.add(key)
                        else:
                            try:
                                self.referenced[key]["texts"].append(text)
                            except KeyError:
                                self.referenced[key] = reference
                                reference["texts"] = [text]

                    case "index":
                        if self.text.subtexts:  # A book: store indexed terms.
                            try:
                                self.index_terms[token.meta["canonical"]].add(text)
                            except KeyError:
                                self.index_terms[token.meta["canonical"]] = set(text)
                        else:  # An essay: skip indexing.
                            del token.meta["canonical"]

                    case "footnote_ref":
                        if not token.meta["subId"]:  # Ignore all but first use of ref.
                            label = token.meta["label"]
                            footnotes[label] = dict(label=label, ref=token, tokens=[])

                    case "footnote_open":
                        current_footnote = footnotes[token.meta["label"]]["tokens"]

                    case "footnote_close":
                        # Exclude the `footnote_close` token.
                        current_footnote.pop()
                        current_footnote = None

                    case "footnote_block_open":
                        footnote_block_pos = pos

                    case _:
                        pass

            if footnote_block_pos is not None:
                # Remove footnote block from text tokens.
                text.tokens = text.tokens[:footnote_block_pos]

            # Collect footnotes into the appropriate text(s), and set numbers.
            match self.footnotes_location:

                case constants.FOOTNOTES_TEXT:
                    text.footnotes = footnotes
                    for number, footnote in enumerate(footnotes.values(), start=1):
                        footnote["ref"].meta["number"] = number
                        footnote["ref"].meta["textid"] = text.identifier
                        footnote["tokens"][0].meta["number"] = number
                        footnote["tokens"][0].meta["textid"] = text.identifier

                case constants.FOOTNOTES_CHAPTER:
                    #  This text is a chapter, or is root text; keep footnotes here.
                    if text.supertext is self.text or text is self.text:
                        text.footnotes = footnotes
                        for number, footnote in enumerate(footnotes.values(), start=1):
                            footnote["ref"].meta["number"] = number
                            footnote["ref"].meta["textid"] = text.identifier
                            footnote["tokens"][0].meta["number"] = number
                            footnote["tokens"][0].meta["textid"] = text.identifier
                    # This is part of a chapter; collect footnotes in chapter text.
                    else:
                        chapter = text
                        while chapter.supertext is not self.text:
                            chapter = chapter.supertext
                        for number, footnote in enumerate(
                            footnotes.values(), start=len(chapter.footnotes) + 1
                        ):
                            if footnote["label"] in chapter.footnotes:
                                raise ValueError(
                                    f"footnote label collision '{footnote['label']}' in {text.ordinal_title}"
                                )
                            footnote["ref"].meta["number"] = number
                            footnote["ref"].meta["textid"] = chapter.identifier
                            footnote["tokens"][0].meta["number"] = number
                            footnote["tokens"][0].meta["textid"] = text.identifier
                        chapter.footnotes.update(footnotes)

                case constants.FOOTNOTES_BOOK:
                    # Collect all footnotes in the root text.
                    if text is self.text:
                        self.text.footnotes = footnotes
                        for number, footnote in enumerate(footnotes.values(), start=1):
                            footnote["ref"].meta["number"] = number
                            footnote["ref"].meta["textid"] = text.identifier
                            footnote["tokens"][0].meta["number"] = number
                            footnote["tokens"][0].meta["textid"] = text.identifier
                    else:
                        for number, footnote in enumerate(
                            footnotes.values(), start=len(self.text.footnotes) + 1
                        ):
                            if footnote["label"] in self.text.footnotes:
                                raise ValueError(
                                    f"footnote label collision '{footnote['label']}' in {text.ordinal_title}"
                                )
                            footnote["ref"].meta["number"] = number
                            footnote["ref"].meta["textid"] = text.identifier
                            footnote["tokens"][0].meta["number"] = number
                            footnote["tokens"][0].meta["textid"] = text.identifier
                        self.text.footnotes.update(footnotes)

        if self.reflib and missing_references:
            raise ValueError(f"missing references: {', '.join(sorted(missing))}")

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
            if self.referenced:
                self.write_references()
            if self.index_terms:
                self.write_index()

        else:  # There are no subtexts; an essay.
            self.write_title_page()
            if self.referenced:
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
        for token in text.tokens:
            self.render(token, level=text.level + 2)
        self.write_footnotes_text(text)
        self.write_text_finalize(text)
        for subtext in text.subtexts:
            self.write_text(subtext)

    def write_text_initialize(self, text):
        "Set up for the next text. To be redefined."
        pass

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
            for token in footnote["tokens"]:
                self.render(token)

    def write_references(self):
        "Write the references section, if any references."
        raise NotImplementedError

    def write_index(self):
        "Write the index section. Only for book."
        raise NotImplementedError

    def write_finalize(self):
        "Finalize the document and write to file. Return the filepath actually used."
        raise NotImplementedError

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


class Tx:
    "Translate fixed terms in the code."

    def __init__(self, language):
        self.language = language

    def __call__(self, term):
        try:
            return constants.LEXICON[self.language][term]
        except KeyError:
            return term


class RefLib:
    "Access reflib entries."

    def __init__(self, dirpath):
        if not dirpath:
            raise ValueError("no dirpath provided")
        dirpath = pathlib.Path(dirpath)
        if not dirpath.exists():
            raise IOError(f"no such reflib directory: {dirpath}")
        if not dirpath.is_dir():
            raise IOError(f"reflib path is not a directory: {dirpath}")
        self.dirpath = dirpath

    def __str__(self):
        return str(self.dirpath)

    def __getitem__(self, key):
        "Return the reference as a dictionary, given the key 'Lastname year'."
        filepath = self.dirpath / f"{utils.safe(key)}.md"
        if not filepath.exists():
            raise KeyError(key)
        return text.split_file(filepath)[0]  # Return frontmatter only.
