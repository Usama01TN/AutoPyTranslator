# coding=utf-8
"""
Deep Translator Plugin.
"""
from os.path import dirname
from sys import path

try:
    from inspect import signature
except ImportError:  # Python 2
    signature = None
    from inspect import getargspec

if dirname(__file__) not in path:
    path.append(dirname(__file__))
if dirname(dirname(__file__)) not in path:
    path.append(dirname(dirname(__file__)))

try:
    from ._failover import Failover, FailoverError, key_pool, proxy_pool
    from ..translatorplugin import TranslatorPlugin
except:
    from _failover import Failover, FailoverError, key_pool, proxy_pool
    from translatorplugin import TranslatorPlugin


class DeepTranslatorPlugin(TranslatorPlugin):
    """
    Use the translators exported by the installed deep_translator package.
    """
    _providers = {
        'google': 'GoogleTranslator', u'mymemory': 'MyMemoryTranslator',
        'deepl': 'DeeplTranslator', u'microsoft': 'MicrosoftTranslator',
        'libre': 'LibreTranslator', u'qcri': 'QcriTranslator',
        'yandex': 'YandexTranslator', u'papago': 'PapagoTranslator',
        'baidu': 'BaiduTranslator', u'tencent': 'TencentTranslator',
        'chatgpt': 'ChatGptTranslator', u'pons': 'PonsTranslator',
        'linguee': 'LingueeTranslator',
    }
    _keyProviders = (u'deepl', u'microsoft', u'libre', u'qcri', u'yandex', u'chatgpt')
    _proxyProviders = (u'google', u'mymemory', u'microsoft', u'pons', u'linguee')

    def __init__(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        """
        super(DeepTranslatorPlugin, self).__init__(*args, **kwargs)
        if not self.model:
            self.model = 'google'
        if not self.models:
            self.models = list(self._providers)

    @staticmethod
    def _importProvider(name):
        """
        Import only the selected class; optional providers remain independent.
        """
        if name == 'google':
            from deep_translator import GoogleTranslator
            return GoogleTranslator
        if name == 'mymemory':
            from deep_translator import MyMemoryTranslator
            return MyMemoryTranslator
        if name == 'deepl':
            from deep_translator import DeeplTranslator
            return DeeplTranslator
        if name == 'microsoft':
            from deep_translator import MicrosoftTranslator
            return MicrosoftTranslator
        if name == 'libre':
            from deep_translator import LibreTranslator
            return LibreTranslator
        if name == 'qcri':
            from deep_translator import QcriTranslator
            return QcriTranslator
        if name == 'yandex':
            from deep_translator import YandexTranslator
            return YandexTranslator
        if name == 'papago':
            from deep_translator import PapagoTranslator
            return PapagoTranslator
        if name == 'baidu':
            from deep_translator import BaiduTranslator
            return BaiduTranslator
        if name == 'tencent':
            from deep_translator import TencentTranslator
            return TencentTranslator
        if name == 'chatgpt':
            from deep_translator import ChatGptTranslator
            return ChatGptTranslator
        if name == 'pons':
            from deep_translator import PonsTranslator
            return PonsTranslator
        if name == 'linguee':
            from deep_translator import LingueeTranslator
            return LingueeTranslator
        raise ValueError(u'Unknown provider.')

    def _provider(self, model):
        name = str(model).lower()
        if name == 'libretranslate':
            name = 'libre'
        if name not in self._providers:
            name = next((key for key, value in self._providers.items() if value.lower() == name), name)
        if name not in self._providers:
            raise ValueError(u'Unknown deep-translator provider: {}'.format(model))
        engine = self._importProvider(name)
        return name, engine

    def refreshModels(self):
        """
        Return only providers exported by the installed library.
        """
        self.lastError = ''
        try:
            available = []
            for name in self._providers:
                try:
                    if callable(self._importProvider(name)):
                        available.append(name)
                except ImportError:
                    continue
            if not available:
                raise ImportError(u'No deep-translator providers available.')
            self.models = available
            return self.models
        except Exception as exc:
            self.lastError = str(exc)
            return []

    def _run(self, kwargs, operation):
        name, engine = self._provider(self.model)
        options = dict(kwargs.pop(u'translatorKwargs', {}))
        callOptions = dict(kwargs.pop(u'translateKwargs', {}))
        translatorArgs = tuple(kwargs.pop(u'translatorArgs', ()))
        if 'domain' in kwargs and name == 'qcri':
            callOptions['domain'] = kwargs.pop(u'domain')
        options.update(kwargs)
        # Bind positional backend arguments before supplying shared properties.
        if translatorArgs and signature is None:  # Python 2: map positional arguments by name
            names = getargspec(engine.__init__).args[1:]
            if len(translatorArgs) > len(names):
                raise TypeError(u'Too many positional translator arguments.')
            for nameArg, value in zip(names, translatorArgs):
                options.setdefault(nameArg, value)
            translatorArgs = ()
        elif translatorArgs:
            bound = signature(engine).bind_partial(*translatorArgs, **options)
            for nameArg, parameter in signature(engine).parameters.items():
                if nameArg in bound.arguments and parameter.kind == parameter.POSITIONAL_OR_KEYWORD:
                    options.setdefault(nameArg, bound.arguments[nameArg])
            translatorArgs = ()
        # The parent properties are authoritative for configured languages.
        for nameArg, language in ((u'source', self.languageSource), (u'target', self.languageTarget)):
            if language:
                if nameArg in options and options[nameArg] != language:
                    raise ValueError(u'Set languages using languageSource and languageTarget.')
                options[nameArg] = language
        if name not in self._keyProviders and 'api_key' in options:
            raise ValueError(u'This provider does not expose a single api_key option.')
        keys = key_pool(self.apiKeys, options.pop(u'api_key', None)) if name in self._keyProviders else [None]
        if name == 'yandex':
            explicit = callOptions.pop(u'proxies', options.pop(u'proxies', None))
        else:
            explicit = options.pop(u'proxies', None)
        supports_proxy = name in self._proxyProviders or name == 'yandex'
        if not supports_proxy and (explicit if explicit is not None else self.proxyList):
            raise FailoverError(
                u'This provider does not expose a proxies option; clear proxyList or select another provider.')
        proxies = proxy_pool(self.proxyList, explicit) if supports_proxy else [None]

        def invoke(key, proxy):
            constructor = dict(options)
            call = dict(callOptions)
            if name in self._keyProviders and key is not None:
                constructor['api_key'] = key
            if proxy is not None:
                if name == 'yandex':
                    call['proxies'] = proxy
                else:
                    constructor['proxies'] = proxy
            return operation(engine(*translatorArgs, **constructor), call)

        return Failover(keys, proxies).run(invoke)

    def _setError(self, exc, kwargs):
        # SDK exceptions can contain credentials, response bodies or URLs.
        if isinstance(exc, FailoverError):
            self.lastError = str(exc)
        else:
            self.lastError = type(exc).__name__ + ': Deep Translator operation failed.'

    def refreshLanguages(self, **kwargs):
        """
        Discover language codes for the selected provider and configuration.
        :param kwargs: any
        """
        self.lastError = ''
        try:
            languages = self._run(dict(kwargs), lambda engine, call: engine.get_supported_languages(as_dict=True))
            codes = sorted(set(languages.values()))
            self.setLanguages(self.model, codes)
            return codes
        except Exception as exc:
            self._setError(exc, kwargs)
            return []

    def translate(self, *args, **kwargs):
        """
        Optional positional order: text, source, target.
        Select provider with model. Backend constructor options may be passed
        directly or in translatorKwargs; method options go in translateKwargs.
        :param args: any
        :param kwargs: any
        :return: str | unicode
        """
        self.lastError = ''
        try:
            if len(args) > 3:
                raise TypeError(u'Expected at most text, source, target.')
            for i, name in enumerate((u'text', u'languageSource', u'languageTarget')):
                if name in kwargs:
                    setattr(self, name, kwargs.pop(name))
                elif i < len(args):
                    setattr(self, name, args[i])
            if 'model' in kwargs:
                self.model = kwargs.pop(u'model')
            if not hasattr(self.text, 'encode'):
                raise TypeError(u'Text must be a string')
            if not self.text.strip():
                return self.text
            if not self.languageSource or not self.languageTarget or self.languageTarget == 'auto':
                raise ValueError(u'Specify source and target languages (auto is source-only).')
            if self.languageSource == self.languageTarget:
                return self.text
            result = self._run(dict(kwargs), lambda engine, call: engine.translate(self.text, **call))
            if not hasattr(result, 'encode'):
                raise TypeError(u'Expected a single translated string from the provider.')
            return result
        except Exception as exc:
            self._setError(exc, kwargs)
            return ''
