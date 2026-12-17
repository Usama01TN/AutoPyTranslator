# -*- coding: utf-8 -*-
"""
Test catalog.
"""
from __future__ import unicode_literals
from autopytranslator.catalog import Catalog, CatalogError, list_catalogs
from autopytranslator.compat import to_text
from pytest import raises
from os.path import join
from json import dumps
from os import listdir
import io


def test_roundtrip_unicode_order_and_no_write_when_unchanged(tmpdir):
    d = str(tmpdir)
    cat = Catalog.open(d, 'ar')
    cat.set('Zebra', 'حمار وحشي')
    cat.set('Apple', 'تفاحة')
    assert cat.save() is True and cat.save() is False
    raw = io.open(join(d, 'ar.json'), encoding='utf-8').read()
    assert 'تفاحة' in raw and raw.index('Zebra') < raw.index('Apple')  # not escaped, insertion order kept
    assert Catalog.open(d, 'ar').get('Apple') == 'تفاحة'
    assert not [n for n in listdir(d) if n.endswith('.part')]


def test_pending_skips_translated_but_includes_empty_entries(tmpdir):
    cat = Catalog.open(str(tmpdir), 'fr')
    cat.set('a', 'A')
    cat.add_missing(['a', 'b'])
    assert cat.get('b') is None and cat.data['a'] == 'A'
    assert cat.pending(['a', 'b', 'c']) == ['b', 'c']
    assert cat.pending(['a'], retranslate=True) == ['a']


def test_corrupt_file_is_an_error_not_silently_overwritten(tmpdir):
    path = join(str(tmpdir), 'fr.json')
    io.open(path, 'w', encoding='utf-8').write('{not json')
    with raises(CatalogError):
        Catalog.open(str(tmpdir), 'fr')
    assert io.open(path, encoding='utf-8').read() == '{not json'
    io.open(path, 'w', encoding='utf-8').write('[1, 2]')
    with raises(CatalogError):
        Catalog.open(str(tmpdir), 'fr')


def test_legacy_lowercase_keys_and_listing(tmpdir):
    d = str(tmpdir)
    io.open(join(d, 'de.json'), 'w', encoding='utf-8').write(to_text(dumps({'hello world': 'Hallo Welt'})))
    io.open(join(d, 'default.json'), 'w', encoding='utf-8').write('{}')
    assert Catalog.open(d, 'de').get('  Hello World ') == 'Hallo Welt'
    assert list(list_catalogs(d)) == ['de']
