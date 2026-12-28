"""Parse editor HTML with lxml: one way to read fragments and documents. Does not import Qt."""

from __future__ import annotations

import re
from html import escape

import lxml.html
from lxml import etree
from lxml.html import HtmlElement

__all__ = [
    "HtmlElement",
    "HtmlError",
    "inner_html",
    "is_element",
    "new_element",
    "node_html",
    "parse_document",
    "parse_fragment",
    "tag_name",
    "tags_well_formed",
]

_OPENING = re.compile(r"<(?=[A-Za-z/!?])")
_WELL_FORMED = re.compile(
    r"""</?[A-Za-z][A-Za-z0-9:_-]*(?:\s(?:[^<>"']|"[^"]*"|'[^']*')*)?/?>"""
    r"|<!--.*?-->"
    r"|<![A-Za-z][^>]*>"
    r"|<\?[^>]*>",
    re.DOTALL,
)


def _parser() -> lxml.html.HTMLParser:
    """Return a new parser that reads values over 10 MB, such as an image data URI.

    Without ``huge_tree``, libxml2 cuts those values and gives no error."""
    # A new parser on each call: lxml does not share a parser between threads.
    return lxml.html.HTMLParser(huge_tree=True)


class HtmlError(ValueError):
    """An HTML reading error with a text key, so that the view translates it."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


def tags_well_formed(html: str) -> bool:
    """Return whether all tags in the fragment are well written. Does not use lxml."""
    end = 0
    for opening in _OPENING.finditer(html):
        if opening.start() < end:
            continue
        read = _WELL_FORMED.match(html, opening.start())
        if read is None:
            return False
        end = read.end()
    return True


def parse_fragment(html: str) -> HtmlElement:
    """Return the ``<body>`` containing an HTML fragment (with its leading text as-is)."""
    doc = lxml.html.document_fromstring(f"<html><body>{html}</body></html>", parser=_parser())
    body = doc.find("body")
    if body is None:
        raise HtmlError("error.leer_html")
    return body


def parse_document(text: str) -> HtmlElement:
    """Return the ``<html>`` element of a full HTML document."""
    try:
        return lxml.html.document_fromstring(text, parser=_parser())
    except (etree.ParserError, ValueError) as err:
        raise HtmlError("error.leer_html") from err


def is_element(node: HtmlElement) -> bool:
    """Return whether the node is a tag (not a comment or processing instruction)."""
    return isinstance(node.tag, str)


def tag_name(node: HtmlElement) -> str:
    """Return the lowercase tag name, or "" when the node is not a tag."""
    return node.tag.lower() if isinstance(node.tag, str) else ""


def new_element(tag: str, attributes: dict[str, str]) -> HtmlElement:
    """Return an empty element with that tag and those attributes."""
    element: HtmlElement = lxml.html.Element(tag, attrib=attributes)
    return element


def node_html(node: HtmlElement) -> str:
    """Return the HTML of the node without its tail. Raise ValueError if the tag is invalid."""
    html: str = lxml.html.tostring(node, encoding="unicode", with_tail=False)
    return html


def inner_html(node: HtmlElement) -> str:
    """Return the inner HTML of the node, like ``innerHTML``: escaped text, and children with their tails."""
    parts = [escape(node.text, quote=False) if node.text else ""]
    for child in node:
        parts.append(node_html(child))
        if child.tail:
            parts.append(escape(child.tail, quote=False))
    return "".join(parts)
