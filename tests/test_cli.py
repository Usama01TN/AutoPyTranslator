# -*- coding: utf-8 -*-
"""
Test client.
"""
from __future__ import unicode_literals
from autopytranslator import __main__ as cli
from autopytranslator.__main__ import main
from tests.conftest import FakePlugin
from os.path import exists, join
from json import loads, dumps
from pytest import fixture
import io

APP = 'tr("Hello world")\ntr("Good bye")\n'


def read(path):
    with io.open(path, 'rb') as handle:
        return handle.read().decode('utf-8')


@fixture
def app(tmpdir, monkeypatch):
    monkeypatch.chdir(str(tmpdir))
    for var in ('AUTOPYTRANSLATOR_PROVIDER', 'AUTOPYTRANSLATOR_MODEL'):
        monkeypatch.delenv(var, raising=False)
    with io.open(join(str(tmpdir), 'app.py'), 'wb') as handle:
        handle.write(APP.encode('utf-8'))
    return str(tmpdir)


def test_providers_list_marks_default_and_details_show_endpoint_and_key(capsys):
    assert main(['providers']) == 0
    out = capsys.readouterr().out
    assert 'deep_translator *' in out and 'agentrouter' in out and 'AGENTROUTER_API_KEY' in out
    assert main(['providers', 'agentrouter']) == 0
    out = capsys.readouterr().out
    assert 'https://agentrouter.org/v1' in out and 'temperature' in out and 'extra_prompt' in out


def test_providers_shows_nvidia_with_its_default_model(capsys):
    assert main(['providers']) == 0
    out = capsys.readouterr().out
    assert 'nvidia' in out and 'nvidia/nemotron-3-ultra-550b-a55b' in out and 'NVIDIA_API_KEY' in out
    assert main(['providers', 'nvidia']) == 0
    out = capsys.readouterr().out
    assert 'default model: nvidia/nemotron-3-ultra-550b-a55b' in out and 'https://integrate.api.nvidia.com/v1' in out


def test_nvidia_from_the_command_line_uses_its_default_model_and_accepts_json_options(
        app, monkeypatch, capsys, http_mock):
    from tests.conftest import FakeResponse
    monkeypatch.setenv('NVIDIA_API_KEY', 'nvapi-env')
    rec = http_mock(FakeResponse(200, {'choices': [{'finish_reason': 'stop', 'message': {'content': 'Bonjour'}}]}))
    assert main(['text', 'Hello there', '-t', 'fr', '-f', 'en', '-p', 'nvidia', '-q']) == 0
    assert capsys.readouterr().out.strip() == 'Bonjour'
    body = rec.calls[0]['json']
    assert body['model'] == 'nvidia/nemotron-3-ultra-550b-a55b' and body['chat_template_kwargs'] == {
        'enable_thinking': False}
    # the form shown in the README to let the model think again
    assert main(['text', 'Hello there', '-t', 'fr', '-f', 'en', '-p', 'nvidia', '-q', '-o',
                 'chat_template_kwargs={"enable_thinking": true}']) == 0
    assert rec.calls[1]['json']['chat_template_kwargs'] == {'enable_thinking': True}


def test_scan_lists_strings_without_network(app, capsys):
    assert main(['scan', 'app.py']) == 0
    out = capsys.readouterr().out
    assert 'Hello world' in out and '2 string(s)' in out
    assert main(['scan', 'app.py', '--json']) == 0
    assert len(loads(capsys.readouterr().out)['strings']) == 2


def test_translate_with_chosen_provider_model_and_option(app, capsys):
    code = main(['translate', 'app.py', '--to', 'fr,ar', '--from', 'en', '-p', 'fake', '-m', 'm2', '-q',
                 '-o', 'foo=1'])
    assert code == 0  # options are forwarded to the plugin untouched
    assert FakePlugin.calls[0][3] == {'foo': 1}
    del FakePlugin.calls[:]
    assert main(['translate', 'app.py', '--to', 'fr,ar', '--from', 'en', '-p', 'fake', '-m', 'm2', '-q']) == 0
    assert loads(read(join(app, 'languages', 'ar.json')))['Good bye'] == '[ar] Good bye'
    assert 'fake:m2' in capsys.readouterr().err


def test_version_1_invocation_and_flags_still_work(app):
    assert main(['app.py', '--to-languages', 'de', '--from-language', 'en', '-p', 'fake', '--apikey', 'k',
                 '--translate-all', '-q']) == 0
    assert exists(join(app, 'languages', 'de.json'))


def test_platform_flag_maps_to_the_deep_translator_engine(app):
    try:
        from unittest.mock import patch
    except ImportError:
        from mock import patch
    with patch('deep_translator.MyMemoryTranslator.translate', return_value='Bonjour'):
        code = main(['translate', 'app.py', '--to', 'fr', '-f', 'en', '--platform', 'MyMemoryTranslator', '-q'])
    assert code == 0 and 'Bonjour' in read(join(app, 'languages', 'fr.json'))


def test_inplace_needs_confirmation_when_not_interactive(app, capsys):
    code = main(['translate', 'app.py', '--to', 'fr', '-f', 'en', '-p', 'fake', '--mode', 'inplace'])
    assert code == 2 and '--yes' in capsys.readouterr().err
    assert read(join(app, 'app.py')) == APP
    assert main(['translate', 'app.py', '--to', 'fr', '-f', 'en', '-p', 'fake', '--mode', 'inplace', '-y', '-q']) == 0
    assert '[fr] Hello world' in read(join(app, 'app.py'))


def test_config_file_supplies_provider_model_targets_and_flags_override(app):
    with io.open(join(app, 'autopytranslator.json'), 'w', encoding='utf-8') as handle:
        handle.write(dumps({'provider': 'fake', 'model': 'from-config', 'source': 'en', 'targets': ['es'],
                            'providers': {'fake': {'model': 'from-table', 'temperature': 0.3}}}).decode('utf-8')
                     if isinstance(dumps({}), bytes) else dumps(
            {'provider': 'fake', 'model': 'from-config', 'source': 'en', 'targets': ['es'],
             'providers': {'fake': {'model': 'from-table', 'temperature': 0.3}}}))
    assert main(['translate', 'app.py', '-q']) == 0
    assert exists(join(app, 'languages', 'es.json'))
    assert FakePlugin.calls[0][3] == {'temperature': 0.3}  # table options reach the plugin
    assert main(['translate', 'app.py', '-q', '--to', 'it', '-m', 'cli-model']) == 0
    assert exists(join(app, 'languages', 'it.json'))


def test_environment_selects_provider(app, monkeypatch, capsys):
    monkeypatch.setenv('AUTOPYTRANSLATOR_PROVIDER', 'fake')
    assert main(['text', 'Hello', '--to', 'fr', '-q']) == 0
    assert '[fr] Hello' in capsys.readouterr().out


def test_text_command_and_missing_target_message(app, capsys):
    assert main(['text', 'Good morning', '-t', 'de', '-p', 'fake', '-f', 'en', '-q']) == 0
    assert capsys.readouterr().out.strip() == '[de] Good morning'
    assert main(['translate', 'app.py', '-p', 'fake', '-q']) == 2
    assert '--to' in capsys.readouterr().err


def test_dry_run_calls_no_provider(app):
    assert main(['translate', 'app.py', '--to', 'fr', '-f', 'en', '-p', 'fake', '--dry-run', '-q']) == 0
    assert not FakePlugin.calls and not exists(join(app, 'languages'))


def test_missing_key_is_a_clear_exit_2(app, monkeypatch, capsys):
    monkeypatch.delenv('AGENTROUTER_API_KEY', raising=False)
    monkeypatch.delenv('AGENT_ROUTER_TOKEN', raising=False)
    code = main(['text', 'Hi there', '-t', 'fr', '-p', 'agentrouter', '-m', 'gpt-5', '-q'])
    assert code == 2 and 'API key' in capsys.readouterr().err


def test_languages_command_lists_dialects_for_llm_providers(capsys):
    assert main(['languages', '-p', 'omniroute', '-q']) == 0
    out = capsys.readouterr().out
    assert 'aeb' in out and 'Tunisian' in out


def test_interactive_menu_selects_provider_model_and_options(app, monkeypatch, capsys):
    answers = iter(['fake', 'm9', 'temperature=0.5', ''])
    monkeypatch.setattr(cli, '_ask', lambda prompt='': next(answers))
    assert main(['translate', 'app.py', '--to', 'fr', '-f', 'en', '-i', '-q']) == 0
    assert 'fake:m9' in capsys.readouterr().err and FakePlugin.calls[0][3] == {'temperature': 0.5}


def test_interactive_enter_keeps_the_defaults(monkeypatch):
    from autopytranslator.config import resolve_choice
    monkeypatch.setattr(cli, '_ask', lambda prompt='': '')
    choice = cli._interactive_choice(resolve_choice(env={}))
    assert (choice.provider, choice.model) == ('deep_translator', 'google')
