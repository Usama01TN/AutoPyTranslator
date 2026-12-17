# -*- coding: utf-8 -*-
"""
Install extras: every provider can be installed with its own extra, and a missing provider says which one.
"""
from __future__ import unicode_literals
from os.path import dirname, join, isfile
from os import listdir
from pytest import raises
from autopytranslator import providers, registry
from autopytranslator.extras import (ALIASES, HEAVY_EXTRAS, PROVIDER_EXTRA, PROVIDER_EXTRAS, build_extras, extra_for,
                                     install_hint)

PLUGINS = join(dirname(providers.__file__), 'plugins')


def _plugin_provider_ids():
    """
    The provider id of every ``*plugin.py`` in providers/plugins (read from source, so missing packages don't matter).
    """
    names = [n[:-3] for n in listdir(PLUGINS) if n.endswith('plugin.py') and not n.startswith('_')]
    return sorted(set(registry._DISPLAY.get(registry._class_id(n), registry._class_id(n)) for n in names))


def test_every_plugin_has_an_extra():
    ids = _plugin_provider_ids()
    assert 'deep_translator' in ids and 'ctranslate2' in ids and len(ids) >= 15
    for pid in ids:
        assert pid in PROVIDER_EXTRA, '%s has no install extra' % pid
        assert PROVIDER_EXTRA[pid] in PROVIDER_EXTRAS


def test_every_mapping_points_to_a_real_extra_and_plugin():
    assert set(PROVIDER_EXTRA.values()) <= set(PROVIDER_EXTRAS)
    assert set(PROVIDER_EXTRA) <= set(_plugin_provider_ids())
    assert set(ALIASES.values()) <= set(PROVIDER_EXTRAS)


def test_build_extras_has_provider_extras_aliases_all_optional_and_dev():
    extras = build_extras()
    for name in PROVIDER_EXTRAS:
        assert extras[name] == PROVIDER_EXTRAS[name]
    for alias, name in ALIASES.items():
        assert extras[alias] == PROVIDER_EXTRAS[name]
    assert extras['ctranslate2'] == ['ctranslate2; python_version >= "3.6"', 'sentencepiece']
    assert extras['optional'] == extras['all']
    joined = ' '.join(extras['all'])
    for name in PROVIDER_EXTRAS:
        if name not in HEAVY_EXTRAS:
            assert all(req in extras['all'] for req in PROVIDER_EXTRAS[name])
    assert 'torch' not in joined and 'transformers' not in joined
    assert any(req.startswith('pytest') for req in extras['dev'])


def test_extra_names_are_valid_and_requirements_are_well_formed():
    for name, requirements in build_extras().items():
        assert name == name.lower() and ' ' not in name and '_' not in name, name
        for requirement in requirements:
            package = requirement.split(';')[0].strip()
            assert package and package == package.strip() and ' ' not in package, requirement
            if ';' in requirement:
                assert 'python_version' in requirement.split(';', 1)[1], requirement


def test_install_hint():
    assert install_hint('ctranslate2') == 'pip install "autopytranslator[ctranslate2]"'
    assert install_hint('deep_translator') == 'pip install "autopytranslator[deep-translator]"'
    assert extra_for('nope') is None and install_hint('nope') == ''


def test_missing_provider_error_names_the_extra(monkeypatch):
    monkeypatch.setitem(providers.DISCOVERY_ERRORS, 'ctr2plugin', "ModuleNotFoundError: No module named 'sentencepiece'")
    monkeypatch.delitem(providers.AVAILABLE_PLUGINS, 'CTranslate2Plugin', raising=False)
    with raises(registry.ProviderError) as info:
        registry.get_plugin_class('ctranslate2')
    assert 'autopytranslator[ctranslate2]' in str(info.value)


def test_setup_py_reads_the_same_table():
    setup_py = join(dirname(dirname(__file__)), 'setup.py')
    if not isfile(setup_py):  # tests run against an installed copy
        return
    with open(setup_py, 'rb') as handle:
        source = handle.read().decode('utf-8')
    assert "run_path(join(HERE, 'autopytranslator', 'extras.py'))['build_extras']()" in source
    assert "install_requires=['requests']" in source


def test_default_provider_without_its_package_says_which_extra_to_install(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, 'deep_translator', None)  # `import deep_translator` now raises ImportError
    row = [r for r in registry.describe_providers() if r['id'] == 'deep_translator'][0]
    assert row['available'] is False and 'deep_translator' in row['reason']
    with raises(registry.ProviderError) as info:
        registry.Provider('deep_translator').translate('Hello', 'en', 'fr')
    assert info.value.kind == 'config'
    assert 'autopytranslator[deep-translator]' in str(info.value)


def test_providers_command_suggests_the_extra_for_missing_ones(monkeypatch, capsys):
    import sys
    from autopytranslator.__main__ import main
    monkeypatch.setitem(sys.modules, 'deep_translator', None)
    assert main(['providers']) == 0
    out = capsys.readouterr().out
    assert 'pip install "autopytranslator[deep-translator]"' in out and 'autopytranslator[all]' in out
