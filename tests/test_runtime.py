# -*- coding: utf-8 -*-
"""
Test runtime.
"""
from __future__ import unicode_literals
from autopytranslator.registry import ProviderError
from autopytranslator.compat import to_text
from autopytranslator import AutoTranslate
from tests.conftest import FakePlugin
from os.path import join, exists
from json import loads, dumps
from pytest import raises
from os import makedirs
import io


def make(tmpdir, **kw):
    return AutoTranslate(language_dir=join(str(tmpdir), 'languages'), provider='fake', **kw)


def read(path):
    return loads(io.open(path, encoding='utf-8').read())


def test_works_without_update_and_caches_in_the_catalog(tmpdir):
    tr = make(tmpdir, target_language='fr')
    assert tr.translate('Welcome') == '[fr] Welcome'
    assert tr.translate('Welcome') == '[fr] Welcome'
    assert len(FakePlugin.calls) == 1  # the second call is served from the catalog
    assert read(join(str(tmpdir), 'languages', 'fr.json')) == {'Welcome': '[fr] Welcome'}
    assert make(tmpdir, target_language='fr').translate('Welcome') == '[fr] Welcome'
    assert len(FakePlugin.calls) == 1  # a new instance reuses the file


def test_hand_edited_translation_wins_and_source_language_passes_through(tmpdir):
    folder = join(str(tmpdir), 'languages')
    makedirs(folder)
    io.open(join(folder, 'fr.json'), 'w', encoding='utf-8').write(to_text(dumps({'Save': 'Enregistrer'})))
    tr = make(tmpdir, target_language='fr')
    assert tr('Save') == 'Enregistrer' and not FakePlugin.calls
    tr.set_language('en')
    assert tr('Save') == 'Save'


def test_failures_return_the_original_and_are_not_retried_forever(tmpdir):
    FakePlugin.fail_texts = set(['oops'])
    tr = make(tmpdir, target_language='fr')
    assert tr('oops') == 'oops' and 'boom' in tr.last_error
    count = len(FakePlugin.calls)
    assert tr('oops') == 'oops' and len(FakePlugin.calls) == count
    assert not exists(join(str(tmpdir), 'languages', 'fr.json'))


def test_strict_mode_raises(tmpdir):
    FakePlugin.fail_texts = set(['oops'])
    with raises(ProviderError):
        make(tmpdir, target_language='fr', strict=True).translate('oops')


def test_offline_mode_never_calls_a_provider(tmpdir):
    tr = make(tmpdir, target_language='fr', auto_translate=False)
    assert tr('Hello') == 'Hello' and not FakePlugin.calls


def test_default_provider_is_deep_translator_google(tmpdir):
    tr = AutoTranslate(language_dir=str(tmpdir), target_language='fr')
    assert (tr.provider_choice.provider, tr.provider_choice.model) == ('deep_translator', None)
    from autopytranslator.registry import Provider
    assert Provider(tr.provider_choice.provider, tr.provider_choice.model).model == 'google'


def test_switch_provider_model_options(tmpdir):
    tr = make(tmpdir, target_language='fr')
    tr.set_provider('agentrouter', 'gpt-5', {'temperature': 0.2})
    assert tr.provider_choice.label() == 'agentrouter:gpt-5' and tr.provider_choice.options == {'temperature': 0.2}
    tr.set_provider('deep_translator')
    assert tr.provider_choice.model is None  # the provider's own default (google) applies


def test_settings_never_store_api_keys_and_are_reloaded(tmpdir):
    folder = join(str(tmpdir), 'l')
    tr = AutoTranslate(language_dir=folder, target_language='ar', provider='agentrouter', model='gpt-5',
                       provider_options={'api_key': 'sk-secret', 'temperature': 0.2})
    tr.save_settings()
    raw = io.open(join(folder, 'default.json'), encoding='utf-8').read()
    assert 'sk-secret' not in raw
    again = AutoTranslate(language_dir=folder)
    assert again.target_language == 'ar' and again.provider_choice.label() == 'agentrouter:gpt-5'
    assert again.provider_choice.options == {'temperature': 0.2}
    with raises(ValueError):
        tr.set_property('apiKey', 'x')


def test_version_1_api_and_files_still_work(tmpdir):
    folder = join(str(tmpdir), 'languages')
    makedirs(folder)
    io.open(join(folder, 'default.json'), 'w', encoding='utf-8').write(to_text(dumps(
        {'defaultLanguage': 'en', 'selectedLanguage': 'de', 'platform': 'fake', 'apiKey': 'old'})))
    io.open(join(folder, 'de.json'), 'w', encoding='utf-8').write('{}')
    tr = AutoTranslate(language_dir=folder)
    tr.update()
    assert tr.currentLanguage() == {'de': 'German'} and tr.defaultLanguage() == {'en': 'English'}
    assert tr.definedLanguages() == {'de': 'German'}
    assert tr.translate('Hi there') == '[de] Hi there'
    tr.setTranslationTo('fr')
    assert tr.target_language == 'fr'
    tr.translateTo = 'it'  # attribute used by 1.x applications
    assert tr.target_language == 'it'


def test_version_1_constructor_arguments(tmpdir):
    tr = AutoTranslate('Hello', transFrom='en', transTo='fr', platform='GoogleTranslator',
                       lngDir=str(tmpdir), createJsonFile=False, apiKey='k')
    assert tr.provider_choice.provider == 'deep_translator' and tr.provider_choice.model == 'google'
    assert tr.language_dir == join(str(tmpdir), 'languages') and tr.save is False
    assert tr.source_language == 'en' and tr.target_language == 'fr'


def test_translate_many_caches(tmpdir):
    tr = make(tmpdir, target_language='fr')
    assert tr.translate_many(['a b', 'c d', 'a b']) == ['[fr] a b', '[fr] c d', '[fr] a b']
    count = len(FakePlugin.calls)
    tr.translate_many(['a b', 'c d'])
    assert len(FakePlugin.calls) == count
