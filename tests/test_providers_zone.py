# -*- coding: utf-8 -*-
"""
Regression tests for the issues fixed inside autopytranslator/providers (found by running it on Python 2 and 3).
"""
from __future__ import unicode_literals
from autopytranslator.providers.translatorplugin import TranslatorPlugin
from autopytranslator.providers.translatorbase import TranslatorBase
from autopytranslator.providers.plugins import _failover, _llmapi
from autopytranslator import providers
from importlib import import_module
from sys import modules


def test_plugin_discovery_finds_plugins_with_the_right_base_class():
    # The plugins used to import a second copy of TranslatorPlugin, so issubclass() never matched.
    assert 'DeepTranslatorPlugin' in providers.AVAILABLE_PLUGINS
    assert 'AgentRouterPlugin' in providers.AVAILABLE_PLUGINS
    for cls in providers.AVAILABLE_PLUGINS.values():
        if cls.__module__.startswith('autopytranslator.'):
            assert issubclass(cls, TranslatorPlugin)


def test_discovery_does_not_print_and_explains_missing_plugins(capsys):
    import_module('autopytranslator.providers')
    out, err = capsys.readouterr()
    assert 'Warning' not in out and 'Warning' not in err
    assert all(isinstance(reason, type('')) for reason in providers.DISCOVERY_ERRORS.values())


def test_dialect_labels_are_not_corrupted():
    for text in (_llmapi.language_id('Moroccan Arabic'), _llmapi.language_id('Moroccan Darija'),
                 _llmapi.language_id('Tunisian Derja')):
        assert text in ('ary', 'aeb')
    for row in _llmapi._ARABIC_DIALECTS:  # no stray " (u" in any English / Arabic label or alias
        for value in (row[1], row[2]) + tuple(row[4]):
            assert ' (u' not in value, value
    english, arabic = _llmapi._DIALECT_INFO['ary'][1], _llmapi._DIALECT_INFO['ary'][2]
    assert 'Moroccan' in english and ' (u' not in english + arabic


def test_instruction_text_is_not_corrupted():
    from autopytranslator.providers.translatorplugin import TranslatorPlugin as Base
    plugin = Base()
    plugin.model = 'some-model'
    plugin.text, plugin.languageSource, plugin.languageTarget = 'Hello there', 'en', 'fr'
    prompt = _llmapi.translation_input(plugin, '')
    assert 'tone, line breaks' in prompt and 'uline' not in prompt


def test_failover_unwraps_chained_exceptions_without_dunder_cause_on_python_2():
    # Python 2 exceptions have no __cause__/__context__: this used to raise AttributeError.
    assert _failover.failure_kind(ValueError('plain')) is None
    chained = ValueError('wrapper')
    chained.__cause__ = _failover.HTTPFailure(401)
    assert _failover.failure_kind(chained) == _failover._status_kind(401)


def test_translatorbase_uses_translate_and_the_installed_package():
    class Echo(TranslatorPlugin):
        def translate(self, *args, **kwargs):
            self.lastError = ''
            return 'echo:' + (self.text or '')

    providers.Echo = Echo  # TranslatorBase looks plugin classes up on the providers package
    try:
        assert 'DeepTranslatorPlugin' in TranslatorBase.providers()
        assert TranslatorBase().parse({'Echo': [{'text': 'hi'}]}) == 'echo:hi'
    finally:
        del providers.Echo


def test_libretranslate_and_argos_option_error_lists_valid_names_without_stray_u():
    from autopytranslator.providers.plugins.libretransplugin import LibreTranslatePlugin
    plugin = LibreTranslatePlugin()
    plugin.text, plugin.languageSource, plugin.languageTarget = 'Hi', 'en', 'fr'
    plugin.translate(bogus_option=1)
    assert ', u' not in plugin.lastError


def test_ollama_plugin_is_available_without_the_optional_sdk():
    assert 'OllamaPlugin' in providers.AVAILABLE_PLUGINS


def test_translators_plugin_does_not_geolocate_on_import():
    if 'translators' in modules or 'TranslatorsPlugin' in providers.AVAILABLE_PLUGINS:
        from os import environ
        assert environ.get('translators_default_region')
