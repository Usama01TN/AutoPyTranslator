# coding=utf-8
"""
translatorai (RedPiarOfficial/AiTranslator) plugin.
"""
from translatorai import Translator
from os.path import dirname
from sys import path

if dirname(__file__) not in path:
    path.append(dirname(__file__))
if dirname(dirname(__file__)) not in path:
    path.append(dirname(dirname(__file__)))

try:
    from ..translatorplugin import TranslatorPlugin
except:
    from translatorplugin import TranslatorPlugin


class TranslatorAIPlugin(TranslatorPlugin):
    """
    Call the installed translatorai client and extract translated_text.
    """
    _providers = (u'google', u'deepl', u'amazon', u'modern_mt', u'libre')

    def __init__(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        """
        super(TranslatorAIPlugin, self).__init__(*args, **kwargs)
        if not self.model:
            self.model = 'google'
        if not self.models:
            self.models = list(self._providers)

    def refreshModels(self):
        """
        :return: list[str | unicode]
        """
        self.lastError = ''
        try:
            self.models = [name for name in self._providers if callable(getattr(Translator, name, None))]
            return self.models
        except Exception as exc:
            self.lastError = str(exc)
            return []

    def refreshLanguages(self):
        """
        The published API does not expose provider language discovery.
        """
        self.lastError = ''
        codes = self.getLanguages(self.model)
        if not codes:
            self.lastError = 'translatorai has no language discovery API; configure setLanguages() manually.'
        return list(codes)

    def _engine(self, kwargs):
        # The current library constructor accepts no backend options. Forward only
        # explicitly supplied native arguments, rather than inventing parameters.
        options = dict(kwargs.pop(u'translatorKwargs', {}))
        backendArgs = tuple(kwargs.pop(u'translatorArgs', ()))
        callOptions = dict(kwargs.pop(u'translateKwargs', {}))
        callOptions.update(kwargs)
        if backendArgs or options or callOptions:
            raise ValueError(u'translatorai 1.0.1 accepts only text, target and source; no extra backend options.')
        if self.proxyList:
            raise ValueError(u'translatorai does not expose per-client proxy configuration.')
        return Translator()

    def translate(self, *args, **kwargs):
        """
        Optional positional order: text, source, target; native order is text, target, source.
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
            source = self.languageSource or 'auto'
            if not self.languageTarget or self.languageTarget == 'auto':
                raise ValueError(u'Specify a target language other than auto.')
            if source == self.languageTarget:
                return self.text
            name = self.model.lower().replace(u'-', u'_')
            if name == 'modernmt':
                name = 'modern_mt'
            if name not in self._providers:
                raise ValueError(u'Unknown translatorai provider: {}'.format(self.model))
            engine = self._engine(dict(kwargs))
            method = getattr(engine, name, None)
            if not callable(method):
                raise ImportError(u'Provider unavailable in the installed translatorai version.')
            response = method(self.text, self.languageTarget, source)
            if not isinstance(response, dict) or not isinstance(response.get(u'response'), dict):
                raise ValueError(u'Invalid translatorai response: missing response object.')
            result = response['response'].get(u'translated_text')
            if not hasattr(result, 'encode'):
                raise ValueError(u'Invalid translatorai response: missing translated_text string.')
            return result
        except Exception as exc:
            self.lastError = str(exc) or type(exc).__name__
            return ''

    def detect(self, text=None):
        """
        Return the detected language code or an empty string on error.
        """
        self.lastError = ''
        try:
            text = self.text if text is None else text
            if not hasattr(text, 'encode') or not text.strip():
                raise ValueError(u'Provide nonempty text to detect.')
            engine = self._engine({})
            code = engine.detect(text)['data']['language_probability']['code']
            if not hasattr(code, 'encode') or not code:
                raise ValueError(u'Invalid translatorai detection result.')
            return code
        except Exception as exc:
            self.lastError = str(exc) or type(exc).__name__
            return ''
