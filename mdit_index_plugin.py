"Markdown-it-py plugin for [#term|canonical] style markup for term indexing."

__all__ = ["index_plugin"]

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline


def tokenize(state: StateInline, silent: bool) -> bool:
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


def index_plugin(md: MarkdownIt) -> None:
    "Markdown-it-py plugin to introduce index markup using [# ]."
    md.inline.ruler.after("emphasis", "index", tokenize)
