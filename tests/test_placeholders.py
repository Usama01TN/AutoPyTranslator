# -*- coding: utf-8 -*-
"""
Test placeholders.
"""
from __future__ import unicode_literals
from autopytranslator.placeholders import PlaceholderError, protect, restore, same_placeholders
from pytest import raises


def test_roundtrip_and_false_positives():
    text = 'Hi {name}, %d new <b>items</b> (100% sure) {{raw}} %(user)s'
    protected, items = protect(text)
    assert '{name}' not in protected and '100% sure' in protected
    assert restore(protected, items) == text


def test_restore_detects_lost_token():
    protected, items = protect('a {x} b')
    with raises(PlaceholderError):
        restore('a b', items)


def test_restore_tolerates_spacing_added_by_engines():
    assert restore('a { { 0 } } b', ['{x}']) == 'a {x} b'


def test_same_placeholders():
    assert same_placeholders('Hi {n}', 'Salut {n}')
    assert not same_placeholders('Hi {n}', 'Salut {nom}')
    assert not same_placeholders('%s and %s', '%s')
