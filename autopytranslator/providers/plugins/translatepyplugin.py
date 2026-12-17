# coding=utf-8
"""
Animenosekai translate (translatepy) plugin.
"""
from translatepy.utils.request import Request
from translatepy import Translator
from os.path import dirname
from sys import path

if dirname(__file__) not in path:
    path.append(dirname(__file__))
if dirname(dirname(__file__)) not in path:
    path.append(dirname(dirname(__file__)))

try:
    from ._failover import Failover, FailoverError, proxy_pool
    from ..translatorplugin import TranslatorPlugin
except:
    from _failover import Failover, FailoverError, proxy_pool
    from translatorplugin import TranslatorPlugin


class TranslatePyPlugin(TranslatorPlugin):
    """
    Use an individual translatepy service or its aggregate Translator.
    """
    _providers = {
        'google': 'GoogleTranslate', u'googlev1': 'GoogleTranslateV1',
        'googlev2': 'GoogleTranslateV2', u'bing': 'BingTranslate',
        'deepl': 'DeeplTranslate', u'libre': 'LibreTranslate',
        'mymemory': 'MyMemoryTranslate', u'reverso': 'ReversoTranslate',
        'translatecom': 'TranslateComTranslate', u'yandex': 'YandexTranslate',
        'microsoft': 'MicrosoftTranslate',
    }

    def __init__(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        """
        super(TranslatePyPlugin, self).__init__(*args, **kwargs)
        if not self.model:
            self.model = 'google'
        if not self.models:
            self.models = ['auto'] + list(self._providers)

    @staticmethod
    def _importProvider(name):
        """
        Import only the selected class; optional providers remain independent.
        """
        if name == 'google':
            from translatepy.translators import GoogleTranslate
            return GoogleTranslate
        if name == 'googlev1':
            from translatepy.translators import GoogleTranslateV1
            return GoogleTranslateV1
        if name == 'googlev2':
            from translatepy.translators import GoogleTranslateV2
            return GoogleTranslateV2
        if name == 'bing':
            from translatepy.translators import BingTranslate
            return BingTranslate
        if name == 'deepl':
            from translatepy.translators import DeeplTranslate
            return DeeplTranslate
        if name == 'libre':
            from translatepy.translators import LibreTranslate
            return LibreTranslate
        if name == 'mymemory':
            from translatepy.translators import MyMemoryTranslate
            return MyMemoryTranslate
        if name == 'reverso':
            from translatepy.translators import ReversoTranslate
            return ReversoTranslate
        if name == 'translatecom':
            from translatepy.translators import TranslateComTranslate
            return TranslateComTranslate
        if name == 'yandex':
            from translatepy.translators import YandexTranslate
            return YandexTranslate
        if name == 'microsoft':
            from translatepy.translators import MicrosoftTranslate
            return MicrosoftTranslate
        raise ValueError(u'Unknown provider.')

    def _provider(self):
        name = self.model.lower()
        if name == 'auto':
            return Translator
        name = next((key for key, value in self._providers.items() if name in (key, value.lower())), name)
        if name not in self._providers:
            raise ValueError(u'Unknown translatepy provider: {}'.format(self.model))
        return self._importProvider(name)

    def refreshModels(self):
        """
        :return: list[sstr | unicode]
        """
        self.lastError = ''
        try:
            available = ['auto'] if callable(Translator) else []
            for name in self._providers:
                try:
                    if callable(self._importProvider(name)):
                        available.append(name)
                except ImportError:
                    continue
            self.models = available
            return self.models
        except Exception as exc:
            self.lastError = str(exc)
            return []

    def refreshLanguages(self):
        """
        Best-effort static provider codes; no universal language list is assumed.
        """
        self.lastError = ''
        try:
            codes = getattr(self._provider(), u'_supported_languages', None)
            if not codes:
                raise ValueError(u'This provider does not expose a static language list.')
            codes = sorted(code for code in codes if hasattr(code, 'encode'))
            self.setLanguages(self.model, codes)
            return codes
        except Exception as exc:
            self.lastError = str(exc)
            return []

    def _run(self, kwargs, source):
        options = dict(kwargs.pop(u'translatorKwargs', {}))
        callOptions = dict(kwargs.pop(u'translateKwargs', {}))
        backendArgs = tuple(kwargs.pop(u'translatorArgs', ()))
        options.update(kwargs)
        explicit = options.pop(u'proxies', None)
        if set(callOptions).intersection((u'text', u'destination_language', u'source_language')):
            raise ValueError(u'Use text, languageSource and languageTarget instead.')
        if 'request' in options:
            if explicit is not None:
                raise ValueError(u'Use a custom request or proxies, not both.')
            proxies = [None]  # An explicit custom request owns its own proxy policy.
        else:
            proxies = proxy_pool(self.proxyList, explicit)
            if backendArgs and proxies != [None]:
                raise ValueError(u'Use keyword backend options or an explicit request with proxyList.')
        engine = self._provider()

        def invoke(_, proxy):
            constructor = dict(options)
            if proxy is not None:
                # Native Request accepts one shared URL, but its requests.Session
                # supports independent HTTP and HTTPS mappings. A fresh Request
                # prevents rotation from overwriting these mappings.
                request = Request()
                request.session.proxies.update(proxy)
                constructor['request'] = request
            return engine(*backendArgs, **constructor).translate(
                self.text, self.languageTarget, source, **callOptions).result

        return Failover([None], proxies).run(invoke)

    def translate(self, *args, **kwargs):
        """
        Optional positional order: text, source, target; backend options in this call only.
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
                raise TypeError(u'text must be a string.')
            if not self.text.strip():
                return self.text
            source = self.languageSource or 'auto'
            if not self.languageTarget or self.languageTarget == 'auto':
                raise ValueError(u'Specify a target language other than auto.')
            if source == self.languageTarget:
                return self.text
            result = self._run(dict(kwargs), source)
            if not hasattr(result, 'encode'):
                raise TypeError(u'Expected a single translated string.')
            return result
        except Exception as exc:
            self.lastError = str(exc) if isinstance(exc, FailoverError) else type(
                exc).__name__ + ': Translation failed.'
            return ''
