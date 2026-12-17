# -*- coding: utf-8 -*-
"""
Test registry.
"""
from __future__ import unicode_literals
from autopytranslator.registry import DEFAULT_MODEL, DEFAULT_PROVIDER, Provider, ProviderError, describe_providers, \
    get_plugin_class, provider_ids
from tests.conftest import FakeResponse
from pytest import raises

try:
    from unittest.mock import patch
except ImportError:  # Python 2
    from mock import patch

CHAT_OK = {'choices': [{'finish_reason': 'stop', 'message': {'content': 'Bonjour'}}]}


def test_defaults_are_deep_translator_google():
    assert (DEFAULT_PROVIDER, DEFAULT_MODEL) == ('deep_translator', 'google')
    provider = Provider()
    assert provider.id == 'deep_translator' and provider.model == 'google'
    assert provider.label() == 'deep_translator:google'


def test_agentrouter_is_discovered_next_to_the_other_providers():
    ids = provider_ids()
    for expected in ('deep_translator', 'agentrouter', 'openrouter', 'omniroute', 'gemini', 'ollama'):
        assert expected in ids
    row = [r for r in describe_providers() if r['id'] == 'agentrouter'][0]
    assert row['base_url'] == 'https://agentrouter.org/v1' and 'AGENTROUTER_API_KEY' in row['env']


def test_provider_names_are_forgiving_and_unknown_ones_list_the_choices():
    for spelling in ('Agent-Router', 'agent_router', 'AgentRouterPlugin', 'AGENTROUTER'):
        assert get_plugin_class(spelling).__name__ == 'AgentRouterPlugin'
    assert get_plugin_class('deep-translator').__name__ == 'DeepTranslatorPlugin'
    with raises(ProviderError) as info:
        get_plugin_class('nope')
    assert 'Available:' in str(info.value) and 'agentrouter' in str(info.value)


def test_unavailable_plugin_reports_its_missing_dependency_under_either_name():
    from autopytranslator.registry import unavailable_providers
    missing = unavailable_providers()
    assert 'aaransia' in missing or 'aaransia' in provider_ids()
    for spelling in ('aaransia', 'AaransiaPlugin'):
        if 'aaransia' in missing:
            with raises(ProviderError) as info:
                get_plugin_class(spelling)
            assert 'not available' in str(info.value)
    if 'argostranslate' in missing:  # same id before and after the dependency is installed
        for spelling in ('argostranslate', 'argostrans'):
            with raises(ProviderError):
                get_plugin_class(spelling)


# ------------------------------- deep_translator (default) --------------------------------
def test_deep_translator_google_translates_and_resolves_codes():
    p = Provider()
    with patch('deep_translator.GoogleTranslator.translate', return_value='你好') as tr:
        assert p.translate('Hello', 'auto', 'zh') == '你好'  # zh -> zh-CN for Google
    tr.assert_called_once_with('Hello')
    assert p._resolve('he') == 'iw' and 'zh-CN' in p.list_languages()
    assert 'google' in p.list_models()


def test_deep_translator_model_is_chosen_by_argument():
    p = Provider('deep_translator', 'mymemory')
    assert p.model == 'mymemory'
    with patch('deep_translator.MyMemoryTranslator.translate', return_value='Salut') as tr:
        assert p.translate('Hi', 'en', 'fr') == 'Salut'
    assert tr.called


def test_regional_engines_get_sensible_regional_defaults():
    p = Provider('deep_translator', 'mymemory')
    codes = p.list_languages()
    resolved = dict((c, p._resolve(c)) for c in ('en', 'fr', 'ar', 'zh', 'pt'))
    for code, found in resolved.items():
        assert found in codes and found.split('-')[0] == code  # always one of the engine's own codes
    if 'en-GB' in codes:  # newer deep-translator versions use regional codes
        assert (resolved['en'], resolved['fr'], resolved['ar']) == ('en-GB', 'fr-FR', 'ar-SA')


def test_deep_translator_dialect_gives_a_helpful_error():
    with raises(ProviderError) as info:
        Provider().translate('Hi', 'en', 'aeb')
    assert info.value.kind == 'unsupported' and 'LLM provider' in str(info.value)


def test_deep_translator_engine_errors_become_provider_errors():
    from requests import exceptions
    calls = []

    def boom(self, text):
        calls.append(1)
        raise exceptions.ConnectionError('dns')

    p = Provider('deep_translator', 'google', {'retries': 2})
    with patch('deep_translator.GoogleTranslator.translate', boom):
        with raises(ProviderError) as info:
            p.translate('Hello', 'en', 'fr')
    assert info.value.kind == 'network' and len(calls) == 3  # Free engines are retried, then reported.


# ------------------------------- AgentRouter ------------------------------------------------
def test_agentrouter_request_shape(http_mock):
    rec = http_mock(FakeResponse(200, CHAT_OK))
    p = Provider('agentrouter', 'gpt-5', api_key='sk-secret')
    assert p.translate('Hello', 'en', 'fr') == 'Bonjour'
    call = rec.calls[0]
    assert call['url'] == 'https://agentrouter.org/v1/chat/completions' and call['method'] == 'POST'
    assert call['headers']['Authorization'] == 'Bearer sk-secret'
    assert not set(k.lower() for k in call['headers']) & set(['originator', 'user-agent'])  # No client impersonation.
    body = call['json']
    assert body['model'] == 'gpt-5' and body['stream'] is False and body['messages'][1]['content'] == 'Hello'
    assert 'French' in body['messages'][0]['content'] or 'fr' in body['messages'][0]['content']


def test_agentrouter_key_from_either_documented_env_var(monkeypatch, http_mock):
    monkeypatch.delenv('AGENTROUTER_API_KEY', raising=False)
    monkeypatch.setenv('AGENT_ROUTER_TOKEN', 'tok')
    rec = http_mock(FakeResponse(200, CHAT_OK))
    Provider('agentrouter', 'gpt-5').translate('Hi', 'en', 'fr')
    assert rec.calls[0]['headers']['Authorization'] == 'Bearer tok'
    monkeypatch.setenv('AGENTROUTER_API_KEY', 'main')
    Provider('agentrouter', 'gpt-5').translate('Hi', 'en', 'fr')
    assert rec.calls[1]['headers']['Authorization'] == 'Bearer main'


def test_agentrouter_requires_a_key_and_a_model(monkeypatch):
    monkeypatch.delenv('AGENTROUTER_API_KEY', raising=False)
    monkeypatch.delenv('AGENT_ROUTER_TOKEN', raising=False)
    with raises(ProviderError) as info:
        Provider('agentrouter', 'gpt-5').translate('a b', 'en', 'fr')
    assert info.value.kind == 'auth'
    with raises(ProviderError):
        Provider('agentrouter', None, api_key='k').translate('a b', 'en', 'fr')


def test_agentrouter_errors_never_leak_the_key(http_mock):
    http_mock(FakeResponse(401, {'error': {'message': 'bad key sk-secret-123'}}))
    p = Provider('agentrouter', 'gpt-5', api_key='sk-secret-123', options={'retries': 0})
    with raises(ProviderError) as info:
        p.translate('Hello', 'en', 'fr')
    assert info.value.kind == 'auth' and 'sk-secret-123' not in str(info.value)


def test_agentrouter_lists_models(http_mock):
    rec = http_mock(FakeResponse(200, {'data': [{'id': 'gpt-5'}, {'id': 'claude-x'}]}))
    assert Provider('agentrouter', None, api_key='k').list_models() == ['gpt-5', 'claude-x']
    assert rec.calls[0]['url'] == 'https://agentrouter.org/v1/models'


# ------------------------------- LLM behaviour (original _llmapi) ----------------------------
def test_options_are_forwarded_to_the_api_body_and_extra_prompt_to_the_prompt(http_mock):
    rec = http_mock(FakeResponse(200, CHAT_OK))
    Provider('openrouter', 'm', {'temperature': 0.2, 'max_tokens': 50, 'extra_prompt': 'Use formal tone'},
             api_key='k').translate('Hi there', 'en', 'fr')
    body = rec.calls[0]['json']
    assert body['temperature'] == 0.2 and body['max_tokens'] == 50
    assert 'Use formal tone' in body['messages'][0]['content']
    assert rec.calls[0]['url'].startswith('https://openrouter.ai/')


def test_rate_limit_is_retried_then_succeeds(http_mock):
    rec = http_mock(FakeResponse(429, {}), FakeResponse(200, CHAT_OK))
    assert Provider('openrouter', 'm', api_key='k').translate('Hi', 'en', 'fr') == 'Bonjour'
    assert len(rec.calls) == 2


def test_truncated_or_refused_answers_are_errors(http_mock):
    http_mock(FakeResponse(200, {'choices': [{'finish_reason': 'length', 'message': {'content': 'Bon'}}]}))
    with raises(ProviderError):
        Provider('openrouter', 'm', api_key='k').translate('Hi', 'en', 'fr')


def test_dialect_prompt_for_llm_providers(http_mock):
    rec = http_mock(FakeResponse(200, CHAT_OK))
    Provider('openrouter', 'm', api_key='k').translate('Hello', 'en', 'aeb')
    system = rec.calls[0]['json']['messages'][0]['content']
    assert 'Tunisian' in system and 'Modern Standard Arabic' in system


def test_omniroute_uses_a_local_gateway_without_a_key(http_mock):
    rec = http_mock(FakeResponse(200, CHAT_OK))
    Provider('omniroute', 'm').translate('Hi', 'en', 'fr')
    assert rec.calls[0]['url'].startswith('http://localhost:20128/v1/')
    assert 'Authorization' not in rec.calls[0]['headers']


def test_kind_distinguishes_chat_models_from_classic_engines():
    assert Provider().kind == 'mt' and Provider('agentrouter', 'm', api_key='k').kind == 'llm'


# ------------------------------- NVIDIA ------------------------------------------------------
NVIDIA_MODEL = 'nvidia/nemotron-3-ultra-550b-a55b'


def test_nvidia_is_discovered_with_nemotron_3_ultra_as_its_default_model():
    assert 'nvidia' in provider_ids()
    row = [r for r in describe_providers() if r['id'] == 'nvidia'][0]
    assert row['model'] == NVIDIA_MODEL and row['base_url'] == 'https://integrate.api.nvidia.com/v1'
    assert row['env'] == ['NVIDIA_API_KEY']
    provider = Provider('nvidia')
    assert provider.model == NVIDIA_MODEL and provider.kind == 'llm'
    assert Provider('NVIDIA', 'meta/llama-3.1-70b-instruct').model == 'meta/llama-3.1-70b-instruct'
    assert Provider().id == 'deep_translator'  # the application default did not change


def test_nvidia_request_shape_and_reasoning_is_off_by_default(http_mock):
    rec = http_mock(FakeResponse(200, CHAT_OK))
    assert Provider('nvidia', api_key='nvapi-secret').translate('Hello', 'en', 'fr') == 'Bonjour'
    call = rec.calls[0]
    assert call['url'] == 'https://integrate.api.nvidia.com/v1/chat/completions' and call['method'] == 'POST'
    assert call['headers']['Authorization'] == 'Bearer nvapi-secret'
    body = call['json']
    assert body['model'] == NVIDIA_MODEL and body['stream'] is False and body['messages'][1]['content'] == 'Hello'
    assert body['chat_template_kwargs'] == {'enable_thinking': False}  # translation does not need reasoning


def test_nvidia_reasoning_default_never_overrides_what_the_user_passes(http_mock):
    rec = http_mock(FakeResponse(200, CHAT_OK))
    Provider('nvidia', options={'chat_template_kwargs': {'enable_thinking': True}}, api_key='k').translate(
        'Hi there', 'en', 'fr')
    assert rec.calls[-1]['json']['chat_template_kwargs'] == {'enable_thinking': True}
    Provider('nvidia', options={'reasoning_effort': 'medium'}, api_key='k').translate('Hi there', 'en', 'fr')
    assert rec.calls[-1]['json']['reasoning_effort'] == 'medium' and 'chat_template_kwargs' not in rec.calls[-1]['json']
    Provider('nvidia', options={'translateKwargs': {'chat_template_kwargs': {'enable_thinking': True}}},
             api_key='k').translate('Hi there', 'en', 'fr')
    assert rec.calls[-1]['json']['chat_template_kwargs'] == {'enable_thinking': True}


def test_nvidia_other_models_do_not_get_the_nemotron_switch(http_mock):
    rec = http_mock(FakeResponse(200, CHAT_OK))
    Provider('nvidia', 'meta/llama-3.1-70b-instruct', {'temperature': 0.2}, api_key='k').translate(
        'Hi there', 'en', 'fr')
    body = rec.calls[0]['json']
    assert body['model'] == 'meta/llama-3.1-70b-instruct' and body['temperature'] == 0.2
    assert 'chat_template_kwargs' not in body
    Provider('nvidia', 'nvidia/nemotron-3-super-120b-a12b', api_key='k').translate('Hi there', 'en', 'fr')
    assert rec.calls[1]['json']['chat_template_kwargs'] == {'enable_thinking': False}  # the whole Nemotron 3 family


def test_nvidia_key_comes_from_the_environment_and_is_required(monkeypatch, http_mock):
    rec = http_mock(FakeResponse(200, CHAT_OK))
    monkeypatch.setenv('NVIDIA_API_KEY', 'nvapi-env')
    Provider('nvidia').translate('Hi there', 'en', 'fr')
    assert rec.calls[0]['headers']['Authorization'] == 'Bearer nvapi-env'
    monkeypatch.delenv('NVIDIA_API_KEY')
    with raises(ProviderError) as info:
        Provider('nvidia').translate('Hi there', 'en', 'fr')
    assert info.value.kind == 'auth' and 'API key' in str(info.value)


def test_nvidia_errors_never_leak_the_key_and_models_can_be_listed(http_mock):
    http_mock(FakeResponse(401, {'error': {'message': 'bad key nvapi-secret-123'}}))
    with raises(ProviderError) as info:
        Provider('nvidia', api_key='nvapi-secret-123', options={'retries': 0}).translate('Hi there', 'en', 'fr')
    assert info.value.kind == 'auth' and 'nvapi-secret-123' not in str(info.value)
    rec = http_mock(FakeResponse(200, {'data': [{'id': NVIDIA_MODEL}, {'id': 'meta/llama-3.1-70b-instruct'}]}))
    assert Provider('nvidia').list_models() == [NVIDIA_MODEL, 'meta/llama-3.1-70b-instruct']
    assert rec.calls[0]['url'] == 'https://integrate.api.nvidia.com/v1/models'
