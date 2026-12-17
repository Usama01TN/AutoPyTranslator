# -*- coding: utf-8 -*-
"""
Test engine.
"""
from __future__ import unicode_literals
from autopytranslator.engine import TranslationEngine
from autopytranslator.registry import Provider
from tests.conftest import FakePlugin
from pytest import raises


def engine(*names, **kw):
    return TranslationEngine([Provider(n) for n in names], 'en', **kw)


def sent():
    return [c[0] for c in FakePlugin.calls]


def test_basic_dedup_and_same_language_passthrough():
    eng = engine('fake')
    res = eng.translate_many(['Hello', 'Hello', '  '], 'fr')
    assert res['Hello'].text == '[fr] Hello' and res['  '].text == '  '
    assert len(FakePlugin.calls) == 1
    assert eng.translate_many(['Hello'], 'en')['Hello'].text == 'Hello'  # source == target


def test_classic_engines_get_lines_split_whitespace_kept_and_placeholders_shielded():
    out = engine('fake').translate_one('  Hello {name}\n\nBye %d  ', 'fr')
    assert out == '  [fr] Hello {name}\n\n[fr] Bye %d  '
    assert sent() == ['Hello {{0}}', 'Bye {{0}}']  # the engine never sees the real placeholders


def test_chat_models_get_the_whole_text_unshielded():
    engine('fakechat').translate_one('Line one {x}\nLine two', 'fr')
    assert sent() == ['Line one {x}\nLine two']


def test_mangled_placeholders_fail_instead_of_shipping_broken_text():
    FakePlugin.mangle = True
    res = engine('fake').translate_many(['Hello {name}'], 'fr')['Hello {name}']
    assert not res.ok and 'placeholder' in res.error.lower()


def test_fallback_chain_retries_only_failed_strings():
    FakePlugin.fail_texts = set(['bad one'])
    eng = TranslationEngine([Provider('fake'), Provider('fakechat')], 'en')
    res = eng.translate_many(['good one', 'bad one'], 'fr')
    assert res['good one'].ok and res['bad one'].ok is False
    assert sent().count('good one') == 1  # the good string was never retried


def test_fallback_rescues_a_failing_primary():
    class Flaky(FakePlugin):
        def translate(self, *args, **kwargs):
            self.lastError = 'ValueError: nope'
            return ''

    from autopytranslator import providers
    providers.AVAILABLE_PLUGINS['FlakyPlugin'] = Flaky
    try:
        res = TranslationEngine([Provider('flaky'), Provider('fake')], 'en').translate_many(['Hello there'], 'fr')
    finally:
        del providers.AVAILABLE_PLUGINS['FlakyPlugin']
    assert res['Hello there'].ok and res['Hello there'].text == '[fr] Hello there'
    assert res['Hello there'].provider.startswith('fake:')


def test_fatal_error_stops_instead_of_hammering_the_service():
    FakePlugin.fatal = True
    res = engine('fake').translate_many(['a b', 'c d', 'e f', 'g h'], 'fr')
    assert all(not r.ok for r in res.values()) and len(FakePlugin.calls) == 1


def test_parallel_workers_give_the_same_results():
    texts = ['text %d' % i for i in range(20)]
    res = engine('fake', workers=4).translate_many(texts, 'fr')
    assert [res[t].text for t in texts] == ['[fr] ' + t for t in texts]


def test_target_auto_is_rejected():
    with raises(ValueError):
        engine('fake').translate_many(['x'], 'auto')
