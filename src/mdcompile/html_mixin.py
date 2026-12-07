"Common 'write_*' and 'render_' methods for EPUB3 and HTML."

from contextlib import contextmanager

from . import constants
from . import utils


class HtmlMixin:
    "Common 'write_*' and 'render_' methods for EPUB3 and HTML."

    @contextmanager
    def element(self, tag, **attrs):
        """Context manager for a new element on the stack.
        Create the element with the given tag and attributes in the element
        on the top of the stack and push it onto the stack.
        The element is popped when leaving the context.
        """
        try:
            yield self.push(tag, **attrs)
        finally:
            self.pop()

    def push(self, tag, **attrs):
        """Create the element with the given tag and attributes in the element
        on the top of the stack and push it onto the stack.
        """
        elem = self.top.create(tag, **attrs)
        self.stack.append(elem)
        return elem

    def pop(self):
        return self.stack.pop()

    @property
    def top(self):
        "Return the element on the top of the stack."
        return self.stack[-1]

    def append(self, content):
        "Append the content onto the element on the top of the stack."
        self.top.append(content)

    def write_title_page(self):
        "Write the title page content. If no subtexts, all content except references."
        with self.element("h1"):
            self.append(self.text.title)
        if self.text.subtitle:
            with self.element("h2"):
                self.append(self.text.subtitle)

        if self.text.authors:
            with self.element("h3"):
                for author in self.text.authors:
                    self.append(author)
                    if author != self.text.authors[-1]:
                        self.top.create("br")

        if rights := self.text.frontmatter.get("rights"):
            with self.element("p"):
                self.append(rights)

        with self.element("p"):
            with self.element("em"):
                self.append(f"{self.tx('Last modification')}: ")
                self.append(utils.timeformat(self.text.modified))

        self.write_text_tokens(self.text)

        if self.footnotes_location != constants.FOOTNOTES_BOOK and self.text.footnotes:
            self.write_spacing(4)
            with self.element("h4"):
                self.append(self.tx("Footnotes"))
            self.write_footnotes(self.text)

    def write_heading(self, heading, level):
        "Write heading at the specified level."
        with self.element(f"h{min(level, constants.MAX_LEVEL)}"):
            self.append(heading)

    def write_references_entries(self):
        "Write out the references entries."
        assert self.referenced
        references = sorted(self.referenced.items())
        if self.reference_usage:
            for key, reference in references:
                # Equivalent to <p> element in display, apparently.
                with self.element("dl"):
                    with self.element("dt"):
                        self.write_reference_entry(key, reference)
                    # Texts in which reference is used.
                    with self.element("dd"):
                        for text in reference["texts"]:
                            with self.element("a") as a:
                                a["href"] = self.get_ref_href(key, text)
                                a["class"] = "contrast"
                                a.append(text.ordinal_title)
                            if text is not reference["texts"][-1]:
                                self.top.create("br")
        else:
            for key, reference in references:
                with self.element("p"):
                    self.write_reference_entry(key, reference)

    def write_reference_entry(self, key, reference):
        "Write out a single reference entry."
        with self.element("a", id=self.get_reference_id(key)):
            self.append(" ")  # Avoid problem with non-finished element in HTML.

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
            method = getattr(self, f"write_reference_entry_{reference['type']}")
        except AttributeError:
            raise ValueError(f"unknown reference type {reference['type']}")
        else:
            method(reference)

        # External link.
        if url := reference.get("url"):
            self.append(" ")
            with self.element("a", href=url):
                self.append(url)

        # Cross-references to other databases.
        for key, (label, template) in constants.EXTERNAL_LINKS.items():
            try:
                value = reference[key]
            except KeyError:
                pass
            else:
                self.append(" ")
                with self.element("a", href=template.format(value=value)):
                    self.append(f"{label}:{value}")

    def write_reference_entry_article(self, reference):
        "Write title and bibliographic data for reference of type 'article'."
        self.append(reference["title"].rstrip("."))
        self.append(".")
        if journal := reference.get("journal"):
            self.append(" ")
            with self.element("em"):
                self.append(journal)
        if volume := reference.get("volume"):
            self.append(" ")
            with self.element("em"):
                self.append(volume)
        if issue := reference.get("number"):
            self.append(f" ({issue})")
        if pages := reference.get("pages"):
            self.append(f', {pages.replace("--", "-")}')
        self.append(".")

    def write_reference_entry_book(self, reference):
        "Write title and bibliographic data for reference of type 'book'."
        with self.element("em"):
            self.append(reference["title"].rstrip("."))
            self.append(".")
        if publisher := reference.get("publisher"):
            self.append(" ")
            self.append(publisher)
        if published := reference.get("published"):
            published = published.split("-")[0]
            if published != reference.get("year"):
                self.append(" ")
                self.append(published)
        self.append(".")

    def write_reference_entry_post(self, reference):
        "Write title and bibliographic data for reference of type 'post'."
        self.append(reference["title"].rstrip("."))
        self.append(".")
        if published := reference.get("published"):
            self.append(f" {self.tx('published')} {published}")
        if href := reference.get("href"):
            with self.element("a", href=href):
                self.append(href)
            if accessed := reference.get("accessed"):
                self.append(f" ({self.tx('accessed')} {accessed})")
        self.append(".")

    def write_index_entries(self):
        "Write the index section entries. Only for book."
        assert self.text.subtexts
        assert self.indexed
        items = sorted(self.indexed.items(), key=lambda i: i[0].casefold())
        with self.element("dl"):
            for canonical, texts in items:
                with self.element("dt", id=self.get_index_id(canonical)):
                    self.append(canonical)
                with self.element("dd"):
                    texts = sorted(texts, key=lambda t: t.ordinal)
                    for text in texts:
                        with self.element("a") as a:
                            a["href"] = self.get_indexed_href(canonical, text)
                            a["class"] = "contrast"
                            a.append(text.ordinal_title)
                        if text is not texts[-1]:
                            self.top.create("br")

    def write_spacing(self, spacing):
        self.top.create(
            "hr", style=f"border-width: 0.15em; margin: {spacing}em 4em 1em;"
        )

    def render_heading_open(self, token):
        level = min(self.level + len(token.markup), constants.MAX_LEVEL)
        self.push(f"h{level}")

    def render_heading_close(self, token):
        self.pop()

    def render_paragraph_open(self, token):
        if not token.hidden:  # Tight list: do not output paragraph for it.
            self.push("p")
        # Footnote number, if first paragraph in footnote definition.
        if number := token.meta.get("number"):
            with self.element("strong", id=self.get_footnote_id(token)):
                self.append(f"{number}. ")
        # Paragraph number.
        if self.paragraph_number is not None:
            self.paragraph_number += 1
            with self.element("mark"):
                self.append(str(self.paragraph_number))
                self.append(" ")

    def render_paragraph_close(self, token):
        if not token.hidden:  # Tight list: paragraph not output for it.
            self.pop()

    def render_text(self, token):
        self.append(token.content)

    def render_softbreak(self, token):
        self.append(" ")

    def render_hardbreak(self, token):
        self.top.create("br")

    def render_code_inline(self, token):
        with self.element("code"):
            self.append(token.content)

    def render_em_open(self, token):
        self.push("em")

    def render_em_close(self, token):
        self.pop()

    def render_strong_open(self, token):
        self.push("strong")

    def render_strong_close(self, token):
        self.pop()

    def render_sub_open(self, token):
        self.push("sub")

    def render_sub_close(self, token):
        self.pop()

    def render_sup_open(self, token):
        self.push("sup")

    def render_sup_close(self, token):
        self.pop()

    def render_hr(self, token):
        self.top.create("hr")

    def render_link_open(self, token):
        a = self.push("a")
        if href := token.attrs.get("href"):
            a["href"] = href
        if title := token.attrs.get("title"):
            a["title"] = title

    def render_link_close(self, token):
        self.pop()

    def render_bullet_list_open(self, token):
        self.push("ul", style="margin-bottom: 0.5em;")

    def render_bullet_list_close(self, token):
        self.pop()

    def render_ordered_list_open(self, token):
        self.push("ol", style="margin-bottom: 0.5em;")

    def render_ordered_list_close(self, token):
        self.pop()

    def render_list_item_open(self, token):
        self.push("li")

    def render_list_item_close(self, token):
        self.pop()

    def render_blockquote_open(self, token):
        self.push("blockquote")

    def render_blockquote_close(self, token):
        self.pop()

    def render_code_block(self, token):
        with self.element("pre"):
            with self.element("code"):
                self.append(token.content)

    def render_fence(self, token):
        with self.element("pre"):
            with self.element("code"):
                self.append(token.content)

    def render_footnote_ref(self, token):
        with self.element("sup"):
            with self.element("a", href=self.get_footnote_href(token)):
                with self.element("strong"):
                    self.append(token.meta["number"])

    def render_footnote_anchor(self, token):
        pass

    def render_reference(self, token):
        key = token.meta["key"]
        if reference := self.referenced.get(key):
            with self.element("a") as a:
                a["href"] = self.get_reference_href(token)
                a["id"] = self.get_ref_id(key)
                a["class"] = "contrast"
                a.append(key)
            if self.reference_title:
                self.append(": ")
                with self.element("em"):
                    self.append(reference["title"])
        else:  # Just output the key as-is.
            self.append(key)

    def render_index(self, token):
        if canonical := token.meta.get("canonical"):
            # There is an index, since it is a book.
            with self.element("a") as a:
                a["href"] = self.get_index_href(canonical)
                a["id"] = self.get_indexed_id(canonical)
                a["class"] = "contrast"
                a.append(token.content)
        else:
            # No index, since it is an essay.
            self.append(token.content)

    def get_footnote_id(self, token):
        "Id for the footnote definition."
        raise NotImplemented

    def get_footnote_href(self, token):
        "Href to the footnote definition."
        raise NotImplemented

    def get_ref_id(self, key):
        "Id for the reference in the text."
        return f"__ref__{self.get_reference_id(key)}"

    def get_ref_href(self, key, text):
        "Href to the reference in the text."
        raise NotImplemented

    def get_reference_id(self, key):
        "Id for the reference."
        return f"__reference__{utils.safe(key)}"

    def get_reference_href(self, token):
        "Href to the reference."
        raise NotImplemented

    def get_index_id(self, canonical):
        "Id for the index entry."
        return f"__index__{utils.safe(canonical)}"

    def get_indexed_id(self, canonical):
        "Id for the index term in the text."
        return f"__term__{utils.safe(canonical)}"

    def get_indexed_href(self, canonical, text):
        "Href to the indexed term in the text."
        raise NotImplemented
