# -*- coding: utf-8 -*-
"""
Test languages.
"""
from __future__ import unicode_literals
from autopytranslator.languages import language_name, normalize_code, resolve_language
from autopytranslator.countryLanguage import languages
from pytest import mark, raises


def test_table_is_a_dict_without_countries():
    assert languages['en'] == 'English' and languages['fr'] == 'French'
    assert all(code == code.lower() or '-' in code for code in languages)  # no 'EH' / 'ZW' country rows


@mark.parametrize('raw,expected', [
    ('AR', 'ar'), ('zh_cn', 'zh-CN'), ('Arabic', 'ar'), ('Tunisian Derja', 'aeb'),
    ('aeb-latn', 'aeb-Latn'), ('AUTO', 'auto'), ('pt-br', 'pt-BR'), ('French', 'fr'), ('ary', 'ary'),
])
def test_normalize(raw, expected):
    assert normalize_code(raw) == expected


@mark.parametrize('bad', ['', '  ', 'not a language!!', None])
def test_normalize_rejects(bad):
    with raises(ValueError):
        normalize_code(bad)


def test_names():
    assert language_name('fr') == 'French'
    assert 'Tunisian' in language_name('aeb')


def test_resolve_prefers_language_name_then_region_form():
    supported = {'belgian french': 'fr-BE', 'french': 'fr-FR', 'arabic': 'ar-SA', 'chinese simplified': 'zh-CN'}
    assert resolve_language('fr', supported) == 'fr-FR'
    assert resolve_language('ar', supported) == 'ar-SA'
    assert resolve_language('zh', supported) == 'zh-CN'
    assert resolve_language('xx', supported) is None


def test_resolve_regional_legacy_and_dialects():
    assert resolve_language('pt-BR', ['pt', 'en']) == 'pt'
    assert resolve_language('he', ['iw', 'en']) == 'iw'
    assert resolve_language('ary', {'moroccan arabic': 'ar-MA'}) == 'ar-MA'
    assert resolve_language('aeb', ['ar', 'en']) is None  # dialects are never silently downgraded
