# -*- coding: utf-8 -*-
"""
Test extractor.
"""
from __future__ import unicode_literals
from autopytranslator.extractor import SourceError, compiles, decode_source, ensure_coding_cookie, extract_strings, \
    is_translatable, make_literal, rewrite_source
from pytest import raises, mark
from sys import version_info

SRC = '''"""Module doc."""
import os


def run(self, name):
    print(self.tr("Hello, {name}!"))
    label = _("Café ☕ ouvert")
    x = tr('It\\'s "quoted"')
    y = translate("""Line one
Line two""")
    z = gettext("Part one, " "part two")
    d = {"key": "Some value here"}
    if name == "Administrator":
        open("file.txt", "r")
    return d["Some value here"], "Save the file", "Cancel", "utf-8", "__main__", "https://x.org/a"
'''


def texts(refs):
    return [r.text for r in refs]


def test_calls_scope_finds_only_translation_calls():
    assert texts(extract_strings(SRC)) == [
        'Hello, {name}!', 'Café ☕ ouvert', 'It\'s "quoted"', 'Line one\nLine two', 'Part one, part two']


def test_custom_function_names_and_definitions_are_ignored():
    src = 'x = localize("Hi there")\ny = tr("ignored")\ndef tr(self, text="Default"):\n    pass\n'
    assert texts(extract_strings(src, functions=['localize'])) == ['Hi there']
    assert texts(extract_strings(src)) == ['ignored']  # The def line is not a call


def test_all_scope_is_heuristic_and_skips_code_like_strings():
    found = texts(extract_strings(SRC, scope='all'))
    assert 'Save the file' in found and 'Cancel' in found and 'Some value here' in found
    for skipped in ('Administrator', 'file.txt', 'r', 'utf-8', '__main__', 'https://x.org/a', 'key', 'Module doc.'):
        assert skipped not in found


def test_f_strings_bytes_and_dynamic_calls_are_never_touched():
    src = 'a = tr("x" + y)\nb = tr(name)\nc = tr(b"bytes")\nd = tr("ok one")\n'
    assert texts(extract_strings(src)) == ['ok one']
    if version_info >= (3, 6):
        assert texts(extract_strings('v = tr(f"dyn {x}")\nw = "plain text here"\n', scope='all')) == ['plain text here']


def test_docstrings_opt_in():
    assert 'Module doc.' in texts(extract_strings(SRC, scope='all', include_docstrings=True))


def test_rewrite_keeps_quotes_unicode_and_stays_valid():
    refs = extract_strings(SRC)
    out = rewrite_source(SRC, refs, dict((r.text, 'ترجمة «' + r.text[:5] + '»') for r in refs))
    assert compiles(out.encode('utf-8'))
    assert 'open("file.txt"' in out and 'ترجمة «Café »' in out


@mark.parametrize('translation', ['say "hi"', "it's", 'back\\slash', 'tab\there', 'new\nline', 'end\\', 'a"""b'])
def test_rewrite_survives_hostile_translations(translation):
    for literal in ('tr("x y")', "tr('x y')", 'tr("""x y""")', 'tr(r"x y")', "tr(u'x y')"):
        src = 'v = %s\n' % literal
        out = rewrite_source(src, extract_strings(src), {'x y': translation})
        assert compiles(out.encode('utf-8')), out
        again = extract_strings(out)
        assert [r.text for r in again] == [translation], (literal, out)


def test_crlf_and_multibyte_offsets_are_exact():
    src = 'a = "ééé"\r\nb = tr("Salut à tous")\r\nc = "日本語"; d = tr("Bonjour")\r\n'
    refs = extract_strings(src)
    assert texts(refs) == ['Salut à tous', 'Bonjour']
    out = rewrite_source(src, refs, {'Salut à tous': 'Hi all', 'Bonjour': 'Hello'})
    assert out == 'a = "ééé"\r\nb = tr("Hi all")\r\nc = "日本語"; d = tr("Hello")\r\n'


def test_unchanged_translation_is_a_no_op_and_syntax_problems_are_reported():
    src = 'tr("same")\n'
    assert rewrite_source(src, extract_strings(src), {'same': 'same'}) == src
    with raises(SourceError):
        extract_strings('x = (\n')  # unterminated: cannot tokenize


def test_decode_source_honours_coding_cookie_and_bom():
    data = '# -*- coding: latin-1 -*-\nx = tr(\'caf\xe9\')\n'.encode('latin-1')
    text, enc = decode_source(data)
    assert 'café' in text and 'latin' in enc.lower() or enc == 'latin-1'
    text, enc = decode_source(b'\xef\xbb\xbfx = 1\n')
    assert enc == 'utf-8-sig' and text == 'x = 1\n'


def test_coding_cookie_is_added_only_when_needed():
    assert ensure_coding_cookie('x = "abc"\n', 'utf-8') == 'x = "abc"\n'
    assert ensure_coding_cookie('x = "é"\n', 'utf-8').startswith('# coding=utf-8\n')
    assert ensure_coding_cookie('#!/usr/bin/python\nx = "é"\n', 'utf-8').startswith(
        '#!/usr/bin/python\n# coding=utf-8\n')
    assert ensure_coding_cookie('# -*- coding: utf-8 -*-\nx = "é"\n', 'utf-8').count('coding') == 1


def test_make_literal_styles():
    assert make_literal('a', "'x'") == "'a'" and make_literal('a', '"x"') == '"a"'
    assert make_literal('a\nb', '"""x"""').startswith('"""')


def test_is_translatable_examples():
    assert is_translatable('Save the file') and is_translatable('Cancel') and is_translatable('مرحبا')
    assert not any(is_translatable(t) for t in ('utf-8', 'name', '%s', '{0}', '', '123', 'a@b.co', '/usr/bin'))
