"Compiler parsing and preprocessing Markdown text file(s)."

import os
import pathlib

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.gfm_autolink import gfm_autolink_plugin
from mdit_py_plugins.subscript import sub_plugin
from mdit_py_plugins.superscript import superscript_plugin

from . import constants
from . import text
from . import utils


class Compiler:
    "Compiler to parse and preprocess Markdown text file(s) in Text instances."

    def __init__(self):
        md = MarkdownIt("commonmark", {"typographer": True})
        md.enable("replacements")
        self.md = (
            md.use(footnote_plugin)
            .use(gfm_autolink_plugin)
            .use(sub_plugin)
            .use(superscript_plugin)
            .use(index_plugin)
            .use(reference_plugin)
        )

    def parse(self, text: text.Text):
        # For all texts, parse the Markdown text into tokens.
        self.text = text
        for text in self.text:
            text.tokens = self._replace_inline(self.md.parse(text.text))

    def _replace_inline(self, tokens):
        """Replace an inline token by its children.
        Handles recursion (but does that ever happen?)
        """
        result = []
        for token in tokens:
            if token.type == "inline":
                result.extend(self._replace_inline(token.children))
            else:
                result.append(token)
        return result

    def preprocess(self):
        "Preprocess tokens: collect footnotes, references and index terms."
        # Footnotes location for book in top text frontmatter.
        if self.text.subtexts:
            footnotes_location = self.text.frontmatter.get(
                "footnotes-location", constants.FOOTNOTES_TEXT
            )
        # Footnotes location is always 'text' for essay (single Markdown file).
        else:
            footnotes_location = constants.FOOTNOTES_TEXT

        self.referenced = {}  # Key: reference key, value: reference dict.
        self.unresolved_references = set()
        if not (path := self.text.frontmatter.get("reflib")):
            path = os.environ.get("REFLIB_DIR")
        if path:
            self.reflib = RefLib(path)
        else:
            self.reflib = {}
        self.indexed = {}  # Key: canonical, value: set of texts.

        for text in self.text:
            footnotes = {}  # Key: label; value: definition dict.
            footnote_tokens = None
            footnote_block_open_pos = None

            for pos, token in enumerate(text.tokens):

                # Collect all tokens defining the current footnote definition.
                if footnote_tokens is not None:
                    footnote_tokens.append(token)

                match token.type:

                    case "reference":
                        key = token.meta["key"]
                        try:
                            reference = self.reflib[key]
                        except KeyError:
                            self.unresolved_references.add(key)
                        else:
                            try:
                                self.referenced[key]["texts"].append(text)
                            except KeyError:
                                self.referenced[key] = reference
                                reference["texts"] = [text]

                    case "index":
                        if self.text.subtexts:  # A book: store indexed terms.
                            try:
                                self.indexed[token.meta["canonical"]].add(text)
                            except KeyError:
                                self.indexed[token.meta["canonical"]] = set(text)
                        else:  # An essay: skip indexing.
                            del token.meta["canonical"]

                    case "footnote_ref":
                        if footnote_tokens is not None:
                            raise ValueError(
                                "cannot refer to a footnote within a footnote"
                            )
                        if token.meta["subId"] == 0:  # Ignore all but first use of ref.
                            label = token.meta["label"]
                            footnotes[label] = dict(label=label, ref=token, tokens=[])

                    case "footnote_open":
                        assert footnote_tokens is None
                        # Set the list to contain all tokens defining this footnote.
                        # Implicitly excludes the 'footnote_open' token, which is first.
                        footnote_tokens = footnotes[token.meta["label"]]["tokens"]

                    case "footnote_close":
                        # Exclude the `footnote_close` token, which is last.
                        footnote_tokens.pop()
                        footnote_tokens = None

                    case "footnote_block_open":
                        footnote_block_open_pos = pos

                    case _:
                        pass

            if footnote_block_open_pos is not None:
                # Remove footnote block tokens from text tokens.
                text.tokens = text.tokens[:footnote_block_open_pos]

            # Collect footnotes into the appropriate text(s), and set numbers.
            match footnotes_location:

                case constants.FOOTNOTES_TEXT:
                    text.footnotes = footnotes
                    for number, footnote in enumerate(footnotes.values(), start=1):
                        footnote["ref"].meta["number"] = number
                        footnote["ref"].meta["textid"] = text.identifier
                        footnote["tokens"][0].meta["number"] = number
                        footnote["tokens"][0].meta["textid"] = text.identifier

                case constants.FOOTNOTES_CHAPTER:
                    #  This text is a chapter, or is main text; keep footnotes here.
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
                            footnote["tokens"][0].meta["textid"] = chapter.identifier
                        chapter.footnotes.update(footnotes)

                case constants.FOOTNOTES_BOOK:
                    # Collect all footnotes in the main text.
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


def index_plugin(md: MarkdownIt) -> None:
    "Markdown-it-py plugin to introduce index markup using [# ]."
    md.inline.ruler.after("emphasis", "index", index_tokenize)


def index_tokenize(state: StateInline, silent: bool) -> bool:
    """Parse a `[#term|canonical]` token."""
    start = state.pos
    maximum = state.posMax

    # Don't run any pairs in validation mode (?)
    if silent:
        return False

    if state.src[state.pos] != "[":
        return False

    if state.pos + 1 < state.posMax and state.src[state.pos + 1] != "#":
        return False

    state.pos += 1

    found = False
    while state.pos < maximum:
        if state.src[state.pos] == "]":
            found = True
            break
        state.md.inline.skipToken(state)

    if not found or start + 1 == state.pos:
        state.pos = start
        return False

    content = state.src[start + 2 : state.pos]

    try:
        pos = content.index("|")
    except ValueError:
        term = canonical = content
    else:
        term = content[:pos]
        canonical = content[pos + 1 :]

    # Found a valid pair, so update posMax and pos
    state.posMax = state.pos
    state.pos = start + 1

    # Earlier we checked "not silent", but this implementation does not need it (?)
    token = state.push("index", "", 0)
    token.markup = "[# ]"
    token.content = term
    token.meta["canonical"] = canonical

    state.pos = state.posMax + 1
    state.posMax = maximum
    return True


def reference_plugin(md: MarkdownIt) -> None:
    "Markdown-it-py plugin to introduce reference markup using [@ ]."
    md.inline.ruler.after("emphasis", "reference", reference_tokenize)


def reference_tokenize(state: StateInline, silent: bool) -> bool:
    """Parse a `[@Author 2020]` token."""
    start = state.pos
    maximum = state.posMax

    # Don't run any pairs in validation mode (?)
    if silent:
        return False

    if state.src[state.pos] != "[":
        return False

    if state.pos + 1 < state.posMax and state.src[state.pos + 1] != "@":
        return False

    state.pos += 1

    found = False
    while state.pos < maximum:
        if state.src[state.pos] == "]":
            found = True
            break
        state.md.inline.skipToken(state)

    if not found or start + 1 == state.pos:
        state.pos = start
        return False

    key = state.src[start + 2 : state.pos]

    # Found a valid pair, so update posMax and pos
    state.posMax = state.pos
    state.pos = start + 1

    # Earlier we checked "not silent", but this implementation does not need it (?)
    token = state.push("reference", "", 0)
    token.markup = "[@ ]"
    token.content = ""
    token.meta["key"] = key

    state.pos = state.posMax + 1
    state.posMax = maximum
    return True
