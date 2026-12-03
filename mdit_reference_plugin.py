"Markdown-it-py plugin for [@Author 2020] style markup for publication references."

__all__ = ["reference_plugin"]

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline


def tokenize(state: StateInline, silent: bool) -> bool:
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


def reference_plugin(md: MarkdownIt) -> None:
    "Markdown-it-py plugin to introduce reference markup using [@ ]."
    md.inline.ruler.after("emphasis", "reference", tokenize)
