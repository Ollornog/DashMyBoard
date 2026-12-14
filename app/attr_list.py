"""Attribute lists for markdown-it-py — the port of Python-Markdown's `attr_list` extension.

The syntax of Python-Markdown carries over, colon optional:

    # A heading {: #intro .lead }        → <h1 id="intro" class="lead">
    A paragraph.
    {: .note }                          → <p class="note">  (last line of the block)
    - an item {: .done }                → <li class="done">
    [a link](https://example.com){: .ext title="Opens a new site" }
    ![a picture](/bg/x.png){: .wide }   → attributes on the inline element before it

The inner syntax (`#id`, `.class`, `key=value`, `key="value"`) is parsed by the attribute parser
of mdit-py-plugins. Unlike Python-Markdown this port is an allow-list: only `id`, `class`,
`title` and `lang` pass. Anything else (`onclick`, `style`, `href`) would either be script, an
inline style the CSP refuses, or a way around the link check — a brace group that asks for it is
not an attribute list and stays as text, so a sentence ending in `{key}` keeps its braces.
"""
from __future__ import annotations

import re

from markdown_it import MarkdownIt
from markdown_it.rules_core import StateCore
from markdown_it.token import Token
from mdit_py_plugins.attrs.parse import ParseError, parse

ALLOWED = ("id", "class", "title", "lang")
_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_:.-]{0,63}$")
_CLASS = re.compile(r"^-?[A-Za-z_][A-Za-z0-9_-]{0,63}$")
_LANG = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")

_LEADING = re.compile(r"^\{:?[ \t]*([^{}\n]*?)[ \t]*\}")
_TRAILING = re.compile(r"[ \t]*\{:?[ \t]*([^{}\n]*?)[ \t]*\}[ \t]*$")

_BLOCKS = ("heading_open", "paragraph_open")
_INLINE_AFTER = ("link_close", "image", "code_inline")


def parse_list(inner: str) -> dict[str, str] | None:
    """`#a .b title="c"` → {'id': 'a', 'class': 'b', 'title': 'c'}; None if it is no valid,
    allowed attribute list (then the braces are text)."""
    if not inner.strip():
        return None
    try:
        _, attrs = parse("{" + inner + "}")
    except ParseError:
        return None
    if not attrs or any(k not in ALLOWED for k in attrs):
        return None
    if "id" in attrs and not _ID.match(attrs["id"]):
        return None
    if "class" in attrs and not all(_CLASS.match(c) for c in attrs["class"].split()):
        return None
    if "lang" in attrs and not _LANG.match(attrs["lang"]):
        return None
    if "title" in attrs and len(attrs["title"]) > 200:
        return None
    return attrs


def _apply(token: Token, attrs: dict[str, str]) -> None:
    for key, value in attrs.items():
        if key == "class":
            token.attrJoin("class", value)
        else:
            token.attrSet(key, value)


def _opening(children: list[Token], index: int) -> Token | None:
    """The token that receives inline attributes: the image or code itself, or the
    `link_open` matching a `link_close`."""
    tok = children[index]
    if tok.type != "link_close":
        return tok
    depth = 0
    for j in range(index, -1, -1):
        if children[j].type == "link_close":
            depth += 1
        elif children[j].type == "link_open":
            depth -= 1
            if depth == 0:
                return children[j]
    return None


def _inline(children: list[Token]) -> None:
    for j in range(1, len(children)):
        child = children[j]
        if child.type != "text" or children[j - 1].type not in _INLINE_AFTER:
            continue
        m = _LEADING.match(child.content)
        if not m:
            continue
        attrs = parse_list(m.group(1))
        target = _opening(children, j - 1)
        if attrs is None or target is None:
            continue
        _apply(target, attrs)
        child.content = child.content[m.end():]


def _block_target(tokens: list[Token], i: int) -> Token | None:
    """The block an inline token belongs to: heading, paragraph, or the list item around a
    hidden (tight list) paragraph."""
    if i == 0 or tokens[i - 1].type not in _BLOCKS:
        return None
    opener = tokens[i - 1]
    if opener.type == "paragraph_open" and opener.hidden and i >= 2 \
            and tokens[i - 2].type == "list_item_open":
        return tokens[i - 2]
    return opener


def _trailing(inline: Token, target: Token) -> None:
    children = inline.children or []
    if not children or children[-1].type != "text":
        return
    last = children[-1]
    m = _TRAILING.search(last.content)
    if not m:
        return
    attrs = parse_list(m.group(1))
    if attrs is None:
        return
    _apply(target, attrs)
    last.content = last.content[:m.start()]
    # On its own last line the list leaves a line break behind; drop it with the text.
    if not last.content and len(children) >= 2 and children[-2].type in ("softbreak", "hardbreak"):
        del children[-2:]
    elif not last.content:
        del children[-1]
    inline.content = _TRAILING.sub("", inline.content)


def _rule(state: StateCore) -> None:
    tokens = state.tokens
    for i, tok in enumerate(tokens):
        if tok.type != "inline" or not tok.children:
            continue
        _inline(tok.children)
        target = _block_target(tokens, i)
        if target is not None:
            _trailing(tok, target)


def attr_list_plugin(md: MarkdownIt) -> None:
    # Right after the inline parse, before `text_join`: an escaped `\{` is still its own token
    # there, so it stays a brace and never opens an attribute list.
    md.core.ruler.after("inline", "attr_list", _rule)
