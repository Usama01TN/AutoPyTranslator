# coding=utf-8
"""
LibreTranslate Plugin.
"""
from requests import get, post
from os.path import dirname
from sys import path

if dirname(__file__) not in path:
    path.append(dirname(__file__))
if dirname(dirname(__file__)) not in path:
    path.append(dirname(dirname(__file__)))

try:
    from ._failover import Failover, key_pool, proxy_pool, redact
    from ..translatorplugin import TranslatorPlugin
except:
    from _failover import Failover, key_pool, proxy_pool, redact
    from translatorplugin import TranslatorPlugin


class LibreTranslatePlugin(TranslatorPlugin):
    """
    Translate using a running LibreTranslate server (local by default).
    """

    def __init__(self, *args, **kwargs):
        super(LibreTranslatePlugin, self).__init__(*args, **kwargs)
        if not self.model:
            self.model = 'libretranslate'
        if not self.models:
            self.models = ['libretranslate']

    def _requestOptions(self, kwargs):
        url = kwargs.pop(u'url', u'http://localhost:5000')
        if not hasattr(url, 'encode') or not url.startswith((u'http://', u'https://')):
            raise ValueError(u'Provide an HTTP or HTTPS LibreTranslate server URL.')
        options = {'timeout': kwargs.pop(u'timeout', 30)}
        proxies = proxy_pool(self.proxyList, kwargs.pop(u'proxies', None))
        for name in (u'verify', u'cert', u'headers'):
            if name in kwargs:
                options[name] = kwargs.pop(name)
        options['allow_redirects'] = False
        return url.rstrip(u'/'), options, proxies

    def refreshModels(self):
        """
        :return: list[str | unicode]
        """
        self.models = ['libretranslate']
        return self.models

    def refreshLanguages(self, **kwargs):
        """
        Populate language codes from the selected server's /languages route.
        """
        self.lastError = ''
        try:
            url, options, proxies = self._requestOptions(kwargs)
            if kwargs:
                raise TypeError(u'Unsupported options: {}'.format(u', '.join(kwargs)))

            def send(_, proxy):
                response = get(url + '/languages', **dict(options, proxies=proxy))
                response.raise_for_status()
                return sorted({item['code'] for item in response.json()})

            languages = Failover([None], proxies).run(send)
            self.setLanguages(u'libretranslate', languages)
            return languages
        except Exception as exc:
            self.lastError = redact(str(exc), proxies=locals().get(u'proxies', []))
            return []

    def translate(self, *args, **kwargs):
        """
        Optional positional order: text, source, target.
        url, api_key, timeout, proxies, format and alternatives are per-call.
        Return the primary translated string, or '' and lastError on failure.
        :param args: any
        :param kwargs: any
        :return: str | unicode
        """
        self.lastError = ''
        keys, proxies = [], []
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
            if self.model != 'libretranslate':
                raise ValueError(u'LibreTranslate uses model="libretranslate".')
            if not hasattr(self.text, 'encode'):
                raise TypeError(u'text must be a string')
            if not self.text.strip():
                return self.text
            if not self.languageSource or not self.languageTarget or self.languageTarget == 'auto':
                raise ValueError(u'Specify source and target language codes (auto is source-only).')
            if self.languageSource == self.languageTarget:
                return self.text
            url, options, proxies = self._requestOptions(kwargs)
            payload = {'q': self.text, u'source': self.languageSource,
                       'target': self.languageTarget, u'format': kwargs.pop(u'format', u'text')}
            for name in (u'alternatives', u'glossary'):
                if name in kwargs:
                    payload[name] = kwargs.pop(name)
            keys = key_pool(self.apiKeys, kwargs.pop(u'api_key', None))
            if kwargs:
                raise TypeError(u'Unsupported options: {}'.format(u', '.join(kwargs)))

            def send(key, proxy):
                body = dict(payload)
                if key:
                    body['api_key'] = key
                response = post(url + '/translate', json=body, **dict(options, proxies=proxy))
                response.raise_for_status()
                return response.json()['translatedText']

            result = Failover(keys, proxies).run(send)
            if not hasattr(result, 'encode'):
                raise TypeError(u'Expected a translated string from LibreTranslate.')
            return result
        except Exception as exc:
            self.lastError = redact(str(exc), keys, proxies)
            return ''
