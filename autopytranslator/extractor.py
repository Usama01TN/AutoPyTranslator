# coding=utf-8
"""
Find translatable strings in Python source and rewrite them safely.
The 1.x tool located strings with regular expressions, which broke on escapes, f-strings and triple quotes, and
its --translate-all mode translated any string that followed one of ``+ % ( [ , / \\ {``. This module reads the
source with Python's own tokenizer, which gives exact positions of every string literal on **every Python
version** (2.7 to the latest; the ``ast`` module reports unreliable positions before Python 3.8).
Scopes
------
calls (default)
    Only literals passed as the first argument of a translation call such as ``tr("Hello")``,
    ``self.translate("Hello")``, ``_("Hello")`` or ``gettext("Hello")``. The function names are configurable.
all
    Every string literal that looks like human text. Docstrings, f-strings, bytes, dictionary keys, subscripts,
    comparisons, ``open()``/``getattr()`` arguments, identifiers, paths and URLs are skipped. This is a
    heuristic: review it with ``autopytranslator scan``.
Rewriting verifies every new literal by evaluating it again, and the complete new file by compiling it (when the
original file compiles on the running Python), so a rewrite cannot silently produce a syntax error.
"""
from __future__ import unicode_literals
from tokenize import TokenError, NL, tok_name, COMMENT, generate_tokens
from re import compile as recompile, UNICODE, match
from warnings import catch_warnings, simplefilter
from codecs import lookup, BOM_UTF8
from ast import literal_eval
import tokenize

try:
    from .compat import text_type, binary_type, is_ascii, to_text
except:
    from compat import text_type, binary_type, is_ascii, to_text

__all__ = ['StringRef', 'DEFAULT_FUNCTIONS', 'SourceError', 'decode_source', 'extract_strings', 'rewrite_source',
           'is_translatable', 'compiles', 'ensure_coding_cookie', 'make_literal']
DEFAULT_FUNCTIONS = ('translate', 'tr', '_', 'gettext')


class SourceError(Exception):
    """
    The file cannot be read, tokenized or rewritten.
    """


class StringRef(object):
    """
    One string literal in a source file (offsets are character offsets).
    """
    __slots__ = ('text', 'start', 'end', 'lineno', 'kind', 'function')

    def __init__(self, text, start, end, lineno, kind, function=None):
        self.text, self.start, self.end = text, start, end
        self.lineno, self.kind, self.function = lineno, kind, function

    def __repr__(self):
        return 'StringRef(%r, line=%d, kind=%s)' % (self.text, self.lineno, self.kind)


# --------------------------------------------------------------------------- #
# Reading
# --------------------------------------------------------------------------- #
_COOKIE = recompile(br'^[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)')


def decode_source(data):
    """
    Decode a Python file honouring its BOM / coding cookie; returns (text, encoding).
    """
    if data.startswith(BOM_UTF8):
        try:
            return data[3:].decode('utf-8'), 'utf-8-sig'
        except UnicodeDecodeError as exc:
            raise SourceError('cannot decode file: %s' % exc)
    encoding = None
    lines = data.splitlines()[:2]
    for index, line in enumerate(lines):
        m = _COOKIE.match(line)
        if m:
            encoding = m.group(1).decode('ascii')
            break
        if line.strip() and not line.lstrip().startswith(b'#'):
            break
    name = encoding or 'utf-8'
    try:
        lookup(name)
        return data.decode(name), name
    except (LookupError, UnicodeDecodeError) as exc:
        raise SourceError('cannot decode file as %s: %s' % (name, exc))


_LINE = recompile(r'[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+')


def _lines(source):
    """
    (lines with their original endings, offset of each line start) using Python's line-ending rules.
    """
    pieces = _LINE.findall(source)
    starts = [0]
    for piece in pieces:
        starts.append(starts[-1] + len(piece))
    return pieces, starts


def compiles(data):
    """
    True when data (bytes) compiles on the running Python.
    """
    try:
        compile(data, '<autopytranslator>', 'exec', 0, True)
        return True
    except (SyntaxError, ValueError, TypeError, OverflowError):
        return False


# --------------------------------------------------------------------------- #
# Literal values
# --------------------------------------------------------------------------- #
_PREFIX = recompile(r'^([A-Za-z]*)')


def _to_unicode(value):
    if isinstance(value, text_type):
        return value
    if isinstance(value, binary_type):
        try:
            return value.decode('utf-8')
        except UnicodeDecodeError:
            return value.decode('latin-1')
    return None


def _literal_value(literal):
    """
    Text value of one string literal token, or None (bytes, f-strings, invalid or unsupported literals).
    """
    prefix = _PREFIX.match(literal).group(1).lower()
    if 'b' in prefix or 'f' in prefix:
        return None
    with catch_warnings():
        simplefilter('ignore')
        try:
            return _to_unicode(literal_eval(literal))
        except (SyntaxError, ValueError, MemoryError, TypeError):
            return None


# --------------------------------------------------------------------------- #
# Heuristics for the "all" scope
# --------------------------------------------------------------------------- #
_NOT_TEXT = recompile(r'^(?:[\w.\-/\\:@#$%+=*?&~]+|https?://\S+|\S+@\S+\.\S+)$', UNICODE)
_ONLY_PLACEHOLDERS = recompile(r'^(?:\{[^{}]*\}|%[#0\-+ ]*\d*(?:\.\d+)?[a-zA-Z%]|[\s\W_])*$', UNICODE)


def is_translatable(text):
    """
    Heuristic: does text look like something a person reads?
    """
    stripped = text.strip()
    if len(stripped) < 2 or not any(ch.isalpha() for ch in stripped):
        return False
    if _ONLY_PLACEHOLDERS.match(stripped):
        return False
    if ' ' not in stripped and '\n' not in stripped and is_ascii(stripped):
        # One ASCII token: only a Capitalised word ("Cancel") counts as UI text; "utf-8", "name" or "a.b/c" are
        # identifiers, keys or paths. Non-ASCII words are kept.
        if _NOT_TEXT.match(stripped) and not (stripped[0].isupper() and stripped[1:].isalpha()):
            return False
        if stripped.islower():
            return False
    return True


_SKIP_CALLS = frozenset(('open', 'getattr', 'setattr', 'hasattr', 'delattr', 'isinstance', 'issubclass',
                         '__import__', 'import_module', 'compile', 'eval', 'exec', 'getLogger', 'environ',
                         'getenv', 'namedtuple', 'TypeVar', 'NewType', 'Path', 'join', 'exists', 'format_map'))
_SKIP_KEYWORDS = frozenset(('encoding', 'mode', 'errors', 'newline', 'dest', 'action', 'type', 'nargs', 'metavar',
                            'prog', 'name', 'key', 'sep', 'end', 'delimiter', 'quotechar', 'level', 'logger'))
_NOT_CALLS = frozenset(('if', 'elif', 'while', 'for', 'in', 'and', 'or', 'not', 'is', 'return', 'yield', 'else',
                        'lambda', 'print', 'assert', 'del', 'with', 'as', 'raise', 'except', 'from', 'import'))
_COMPARE_OPS = frozenset(('==', '!=', '<', '>', '<=', '>='))


# --------------------------------------------------------------------------- #
# Tokens
# --------------------------------------------------------------------------- #
class _Item(object):
    """
    A significant token, or a group of adjacent string literals (implicit concatenation).
    """
    __slots__ = ('type', 'string', 'start', 'end', 'pieces', 'dynamic')

    def __init__(self, type_, string, start, end, pieces=None, dynamic=False):
        self.type, self.string, self.start, self.end = type_, string, start, end
        self.pieces, self.dynamic = pieces or [], dynamic


_FSTRING_START = getattr(tokenize, 'FSTRING_START', None)  # Python 3.12+
_FSTRING_END = getattr(tokenize, 'FSTRING_END', None)
_SKIP_TYPES = (COMMENT, NL)


def _tokenize(pieces):
    normalized = []
    for line in pieces:
        stripped = line.rstrip('\r\n')
        normalized.append(stripped + ('\n' if len(stripped) != len(line) else ''))
    iterator = iter(normalized)
    items, depth, open_item = [], 0, None
    try:
        for token in generate_tokens(lambda: next(iterator, '')):
            kind, string, start, end = token[0], token[1], token[2], token[3]
            if _FSTRING_START is not None and kind == _FSTRING_START:
                if depth == 0:
                    open_item = _Item('STRING', string, start, end, dynamic=True)
                depth += 1
                continue
            if depth:
                if kind == _FSTRING_END:
                    depth -= 1
                    if depth == 0:
                        open_item.end = end
                        open_item.pieces = [string]
                        items.append(open_item)
                continue
            if kind in _SKIP_TYPES:
                continue
            items.append(_Item(tok_name.get(kind, str(kind)), string, start, end))
    except (TokenError, IndentationError, SyntaxError) as exc:
        raise SourceError('cannot tokenize: %s' % (exc,))
    return items


def _group_strings(items):
    grouped = []
    for item in items:
        if item.type == 'STRING':
            dynamic = item.dynamic
            if not dynamic and 'f' in _PREFIX.match(item.string).group(1).lower():
                dynamic = True
            piece = item.pieces if item.dynamic else [item.string]
            if grouped and grouped[-1].type == 'GROUP':
                last = grouped[-1]
                last.pieces.extend(piece)
                last.end = item.end
                last.dynamic = last.dynamic or dynamic
            else:
                grouped.append(_Item('GROUP', '', item.start, item.end, list(piece), dynamic))
        else:
            grouped.append(item)
    return grouped


def _group_value(group):
    if group.dynamic:
        return None
    parts = []
    for piece in group.pieces:
        value = _literal_value(piece)
        if value is None:
            return None
        parts.append(value)
    return ''.join(parts)


# --------------------------------------------------------------------------- #
# Extraction
# --------------------------------------------------------------------------- #
def _type(items, index):
    return items[index].type if 0 <= index < len(items) else None


def extract_strings(source, scope='calls', functions=DEFAULT_FUNCTIONS, include_docstrings=False):
    """
    The translatable string literals of source (text) in file order.
    """
    if scope not in ('calls', 'all'):
        raise ValueError("scope must be 'calls' or 'all'")
    pieces, starts = _lines(source)
    items = _group_strings(_tokenize(pieces))
    functions = set(functions)

    def offset(position):
        row, col = position
        return starts[row - 1] + col

    refs, claimed, stack = {}, set(), []
    statement_start, skip_statement = True, False

    def add(group, kind, function=None):
        value = _group_value(group)
        if value is None or not value.strip():
            return
        start = offset(group.start)
        refs[start] = StringRef(value, start, offset(group.end), group.start[0], kind, function)

    for index, item in enumerate(items):
        kind = item.type
        if kind in ('NEWLINE', 'INDENT', 'DEDENT', 'ENDMARKER'):
            statement_start, skip_statement = True, False
            continue
        if statement_start and kind == 'NAME' and item.string in ('__all__', '__slots__'):
            skip_statement = True
        statement_start = False

        if kind == 'OP':
            if item.string in ('(', '[', '{'):
                previous = items[index - 1] if index else None
                name = previous.string if (item.string == '(' and previous is not None and previous.type == 'NAME'
                                           and previous.string not in _NOT_CALLS) else None
                stack.append(name)
            elif item.string in (')', ']', '}') and stack:
                stack.pop()
            continue

        if kind == 'NAME' and item.string in functions and _type(items, index + 1) == 'OP' \
                and items[index + 1].string == '(' and _type(items, index + 2) == 'GROUP':
            before = items[index - 1] if index else None
            if before is not None and before.type == 'NAME' and before.string in ('def', 'class'):
                continue
            after = items[index + 3] if index + 3 < len(items) else None
            if after is not None and after.type == 'OP' and after.string in (',', ')'):
                claimed.add(index + 2)
                add(items[index + 2], 'call', item.string)
            continue

        if kind != 'GROUP' or scope != 'all' or index in claimed or skip_statement:
            continue
        previous, following = items[index - 1] if index else None, \
            items[index + 1] if index + 1 < len(items) else None
        ptype, ntype = (previous.type if previous else None), (following.type if following else None)
        # string statements (docstrings and stray strings)
        if ptype in (None, 'NEWLINE', 'INDENT', 'DEDENT') and ntype in ('NEWLINE', 'ENDMARKER', None):
            if include_docstrings:
                add(item, 'docstring')
            continue
        pstr = previous.string if previous else ''
        nstr = following.string if following else ''
        if ntype == 'OP' and nstr == ':':  # dictionary keys, 'case' patterns
            continue
        if ptype == 'OP' and pstr == '[' and ntype == 'OP' and nstr == ']':  # subscripts
            continue
        if (ptype == 'OP' and pstr in _COMPARE_OPS) or (ntype == 'OP' and nstr in _COMPARE_OPS) \
                or (ptype == 'NAME' and pstr in ('in', 'is')) or (ntype == 'NAME' and nstr in ('in', 'is')):
            continue
        if stack and stack[-1] in _SKIP_CALLS:
            continue
        if ptype == 'OP' and pstr == '=' and index >= 2 and items[index - 2].type == 'NAME' \
                and items[index - 2].string in _SKIP_KEYWORDS and stack and stack[-1] is not None:
            continue
        value = _group_value(item)
        if value is not None and is_translatable(value):
            add(item, 'literal')
    return [refs[key] for key in sorted(refs)]


# --------------------------------------------------------------------------- #
# Rewriting
# --------------------------------------------------------------------------- #
_ESCAPES = {'\\': '\\\\', '\n': '\\n', '\r': '\\r', '\t': '\\t'}


def _single_line_literal(text, quote):
    out = []
    for ch in text:
        if ch in _ESCAPES:
            out.append(_ESCAPES[ch])
        elif ch == quote:
            out.append('\\' + ch)
        elif ord(ch) < 32 or ch == '\x7f':
            out.append('\\x%02x' % ord(ch))
        else:
            out.append(ch)
    return quote + ''.join(out) + quote


def _triple_literal(text, quote):
    body = text.replace('\\', '\\\\').replace('\r', '\\r').replace(quote * 3, '\\' + quote * 3)
    if body.endswith(quote):
        body = body[:-1] + '\\' + quote
    return quote * 3 + body + quote * 3


def make_literal(new_text, original):
    """
    A string literal for new_text that mimics the quote style of the original literal.
    """
    m = match(r'([A-Za-z]*)(\'\'\'|"""|\'|")', original)
    prefix = ''.join(c for c in (m.group(1) if m else '') if c in 'uU')
    quote = m.group(2) if m else '"'
    candidates = []
    if len(quote) == 3:
        candidates.append(prefix + _triple_literal(new_text, quote[0]))
    else:
        candidates.append(prefix + _single_line_literal(new_text, quote))
    candidates.append(to_text(repr(new_text)))  # on Python 2 this already carries the u prefix
    for literal in candidates:
        if _literal_value(literal) == new_text:
            return literal
    raise SourceError('could not build a valid string literal')  # pragma: no cover


def rewrite_source(source, refs, translations):
    """
    Replace each referenced literal by its translation; returns the new source text.
    """
    changes = []
    for ref in refs:
        new_text = translations.get(ref.text)
        if not new_text or new_text == ref.text:
            continue
        changes.append((ref.start, ref.end, make_literal(new_text, source[ref.start:ref.end])))
    result = source
    for start, end, literal in sorted(changes, reverse=True):
        result = result[:start] + literal + result[end:]
    return result


_ANY_COOKIE = recompile(r'^[ \t\f]*#.*?coding[:=][ \t]*[-\w.]+')


def ensure_coding_cookie(text, encoding):
    """
    Python 2 refuses non-ASCII source without an encoding declaration: add one when translations introduced
    non-ASCII text into a file that has none (harmless on Python 3).
    """
    if is_ascii(text) or encoding == 'utf-8-sig':
        return text
    lines = _LINE.findall(text)
    if any(_ANY_COOKIE.match(line) for line in lines[:2]):
        return text
    newline = '\r\n' if text.count('\r\n') > text.count('\n') // 2 else '\n'
    cookie = '# coding=%s%s' % (encoding, newline)
    index = 1 if lines and lines[0].startswith('#!') else 0
    return ''.join(lines[:index]) + cookie + ''.join(lines[index:])
