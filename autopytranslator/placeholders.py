# coding=utf-8
"""
Protect and validate placeholders around machine translation.
Strings in real programs contain things a translator must not touch: ``{name}``, ``{0:>5}``, ``%s``,
``%(user)s``, ``%d%%`` and HTML tags. Machine translation engines routinely mangle them, which turns a working
program into one that raises KeyError or prints garbage.
* protect() / restore() swap placeholders for neutral ``{{n}}`` tokens while the engine works (classic engines);
* same_placeholders() checks that the final text holds exactly the placeholders of the source (every provider).
  If it does not, the caller keeps the original text instead of shipping a broken string.
"""
from __future__ import unicode_literals
from re import VERBOSE, compile
from collections import Counter

__all__ = ['protect', 'restore', 'placeholders_of', 'same_placeholders', 'PlaceholderError']
_PLACEHOLDER = compile(
    r"""
      \{\{ | \}\}                                              # escaped braces
    | \{[^{}\n]*\}                                             # {0} {name} {name:>10}
    | %\([^)\n]+\)[\#0\-+]*\d*(?:\.\d+)?[diouxXeEfFgGcrsa]     # %(name)s
    | %[\#0\-+]*(?:\d+|\*)?(?:\.(?:\d+|\*))?[diouxXeEfFgGcrsa%]  # %s %d %% %5.2f
    | </?[A-Za-z][^<>\n]*>                                     # <b> </b> <br/>
    """,
    VERBOSE,
)
_TOKEN = compile(r'\{\s*\{\s*(\d+)\s*\}\s*\}')


class PlaceholderError(ValueError):
    """
    A protected placeholder did not survive translation.
    """


def placeholders_of(text):
    """
    Multiset of the placeholders found in text.
    """
    return Counter(match.group(0) for match in _PLACEHOLDER.finditer(text))


def same_placeholders(source, translated):
    return placeholders_of(source) == placeholders_of(translated)


def protect(text):
    """
    Replace placeholders by ``{{n}}`` tokens; returns (new text, list of originals).
    """
    items = []

    def swap(match):
        items.append(match.group(0))
        return '{{%d}}' % (len(items) - 1)

    return _PLACEHOLDER.sub(swap, text), items


def restore(text, items):
    """
    Undo protect(); raises PlaceholderError if a token was lost or duplicated.
    """
    if not items:
        return text
    seen = Counter(int(m.group(1)) for m in _TOKEN.finditer(text))
    if seen != Counter(range(len(items))):
        raise PlaceholderError('a placeholder was lost or duplicated by the translation engine')
    return _TOKEN.sub(lambda m: items[int(m.group(1))], text)
