"Markdown parser."

from markdown_it import MarkdownIt
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.subscript import sub_plugin
from mdit_py_plugins.superscript import superscript_plugin
from mdit_py_plugins.gfm_autolink import gfm_autolink_plugin
from mdit_index_plugin import index_plugin
from mdit_reference_plugin import reference_plugin


def get_tokens(text, flatten=False):
    """Create and set up the Markdown parser.
    Return the list of tokens produced by parsing the Markdown text.
    If `flatten` is True, replaces `inline` tokens by their children.
    """
    md = MarkdownIt("commonmark", {"typographer": True})
    md.enable("replacements")
    md = md.use(footnote_plugin)
    md = md.use(sub_plugin)
    md = md.use(superscript_plugin)
    md = md.use(gfm_autolink_plugin)
    md = md.use(index_plugin)
    md = md.use(reference_plugin)
    tokens = md.parse(text)
    if flatten:
        return replace_inline(tokens)
    else:
        return tokens


def replace_inline(tokens):
    "Replace an inline token by its children. Handles recursion, but does that happen?"
    result = []
    for token in tokens:
        if token.type == "inline":
            result.extend(replace_inline(token.children))
        else:
            result.append(token)
    return result


if __name__ == "__main__":
    TEXT = """- List item 1
- List item 2

1. Second list 1

2. Second list 2
"""
    print()
    for token in get_tokens(TEXT, flatten=True):
        print(token.type, token.hidden, token.content, token.meta)
