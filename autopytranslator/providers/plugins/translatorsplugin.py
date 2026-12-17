# coding=utf-8
"""
UlionTse translators plugin.
"""
from os.path import dirname
from os import environ

# The library geolocates the user's IP address when imported unless the region is given.
environ.setdefault('translators_default_region', 'EN')
from translators import translators_pool, get_languages, translate_text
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


class TranslatorsPlugin(TranslatorPlugin):
    """
    Use the installed translators library; model is the service name.
    """

    def __init__(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        """
        super(TranslatorsPlugin, self).__init__(*args, **kwargs)
        if not self.model:
            self.model = 'bing'

    def _provider(self, translators_pool):
        name = next((item for item in translators_pool if item.lower() == self.model.lower()), None)
        if name is None:
            raise ValueError(u'Unknown translators provider: {}'.format(self.model))
        return name

    def refreshModels(self):
        """
        :return: list[str | unicode]
        """
        self.lastError = ''
        try:
            self.models = list(translators_pool)
            return self.models
        except Exception as exc:
            self.lastError = str(exc)
            return []

    def refreshLanguages(self):
        """
        Get known source codes; get_languages may contact the provider.
        :return: list[str | unicode]
        """
        self.lastError = ''
        try:
            model = self._provider(translators_pool)
            languages = get_languages(translator=model)
            if not isinstance(languages, dict):
                raise TypeError(u'Expected a language map from translators.')
            codes = sorted(languages)
            self.setLanguages(self.model, codes)
            return codes
        except Exception as exc:
            self.lastError = str(exc)
            return []

    def translate(self, *args, **kwargs):
        """
        Optional positional order: text, source, target. Native options are keyword arguments.
        :param args: any
        :param kwargs: any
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
                raise TypeError(u'Text must be a string.')
            if not self.text.strip():
                return self.text
            if not self.languageTarget or self.languageTarget == 'auto':
                raise ValueError(u'Specify a target language other than auto.')
            source = self.languageSource or 'auto'
            if source == self.languageTarget:
                return self.text
            options = dict(kwargs.pop(u'translateKwargs', {}))
            options.update(kwargs)
            if set(options).intersection((u'query_text', u'translator', u'from_language', u'to_language')):
                raise ValueError(u'Use text, model, languageSource and languageTarget instead.')
            if options.get(u'if_use_async') or options.get(u'is_detail_result'):
                raise ValueError(u'translate() requires a synchronous string result.')
            proxies = proxy_pool(self.proxyList, options.pop(u'proxies', None))
            options.setdefault(u'timeout', 30)
            model = self._provider(translators_pool)

            def invoke(_, proxy):
                call = dict(options)
                if proxy is not None:
                    call['proxies'] = proxy
                return translate_text(
                    self.text, translator=model, from_language=source, to_language=self.languageTarget, **call)

            result = Failover([None], proxies).run(invoke)
            if not hasattr(result, 'encode'):
                raise TypeError(u'Expected a single translated string.')
            return result
        except Exception as exc:
            # Do not include request URLs or credentials from backend errors.
            self.lastError = '{}: {}'.format(type(exc).__name__, str(exc)) if isinstance(exc, FailoverError) else type(
                exc).__name__ + ': Translation failed.'
            return ''
