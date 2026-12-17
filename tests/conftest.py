# -*- coding: utf-8 -*-
"""
Conftest.
"""
from __future__ import unicode_literals
from autopytranslator.providers.translatorplugin import TranslatorPlugin
from autopytranslator.providers.plugins import _llmapi
from autopytranslator import providers, registry
from pytest import fixture


@fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr(registry, '_sleep', lambda seconds: None)


class FakeResponse(object):
    """
    Stands in for requests.Response inside the original _llmapi helpers.
    """

    def __init__(self, status=200, payload=None):
        self.status_code = status
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def json(self):
        if self._payload is None:
            raise ValueError('no json')
        return self._payload


class Recorder(object):
    """
    Recorder class.
    """

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, method, url, **kwargs):
        self.calls.append(dict(kwargs, method=method, url=url))
        item = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(item, Exception):
            raise item
        return item


@fixture
def http_mock(monkeypatch):
    def install(*responses):
        recorder = Recorder(*responses)
        monkeypatch.setattr(_llmapi, 'request', recorder)
        return recorder

    return install


class FakePlugin(TranslatorPlugin):
    """
    Fake classic engine
    """
    calls = []
    fail_texts = set()
    mangle = False
    fatal = False

    def translate(self, *args, **kwargs):
        text, source, target = args[0], args[1], args[2]
        self.lastError = ''
        FakePlugin.calls.append((text, source, target, dict(kwargs)))
        if FakePlugin.fatal:
            self.lastError = 'API key required.'
            return ''
        if text in FakePlugin.fail_texts:
            self.lastError = 'ValueError: boom'
            return ''
        if FakePlugin.mangle:
            return 'XX'
        return '[%s] %s' % (target, text)


class FakeChatPlugin(FakePlugin):
    """
    Fake chat model
    """
    _BASE_URL = 'https://fake.invalid/v1'


@fixture(autouse=True)
def _fake_plugins():
    providers.AVAILABLE_PLUGINS['FakePlugin'] = FakePlugin
    providers.AVAILABLE_PLUGINS['FakeChatPlugin'] = FakeChatPlugin
    FakePlugin.calls = []
    FakePlugin.fail_texts = set()
    FakePlugin.mangle = False
    FakePlugin.fatal = False
    yield
    providers.AVAILABLE_PLUGINS.pop('FakePlugin', None)
    providers.AVAILABLE_PLUGINS.pop('FakeChatPlugin', None)
