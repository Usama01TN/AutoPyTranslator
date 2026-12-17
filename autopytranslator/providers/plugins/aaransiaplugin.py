# coding=utf-8
"""
3aransia local library and self-hosted API transliteration adapter.
"""
from aaransia import get_alphabets, transliterate
from os.path import dirname
from sys import path

if dirname(__file__) not in path:
    path.append(dirname(__file__))
if dirname(dirname(__file__)) not in path:
    path.append(dirname(dirname(__file__)))

try:
    from ._llmapi import APIError, options_for, language_id, connection, request_json, set_error, require_text
    from ..translatorplugin import TranslatorPlugin
except:
    from _llmapi import APIError, options_for, language_id, connection, request_json, set_error, require_text
    from translatorplugin import TranslatorPlugin

_ALPHABETS = {'aeb': 'tn', u'ary': 'ma', u'arq': 'al', u'ayl': 'li'}
_MODELS = (u'aaransia', u'3aransia-api')
_CODES = [code + suffix for code in _ALPHABETS for suffix in (u'', u'-Latn')]


class AaransiaPlugin(TranslatorPlugin):
    """
    Transliteration only; project language codes are distinct from alphabet codes.
    """

    def __init__(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        """
        super(AaransiaPlugin, self).__init__(*args, **kwargs)
        if not self.model:
            self.model = _MODELS[0]
        if not self.models:
            self.models = list(_MODELS)
        for model in _MODELS:
            self.setLanguages(model, list(_CODES))

    def refreshModels(self):
        """
        :return: list[str | unicode]
        """
        self.models = list(_MODELS)
        return self.models

    @staticmethod
    def getLanguagePairs():
        """
        :return: list[tuple[str, str]]
        """
        return [(code + suffix, code + other) for code in _ALPHABETS for suffix, other in (
            (u'', u'-Latn'), (u'-Latn', u''))]

    def _remote(self, options):
        if 'api_key' in options or self.apiKeys:
            raise APIError(u'3aransia does not document API key authentication.')
        url, _, transport = connection(self, options, u'http://localhost:5000', (),
                                       key_required=False, allow_custom=True)
        return url, transport

    def getAlphabets(self, **kwargs):
        self.lastError = ''
        try:
            options = dict(kwargs)
            if self.model == _MODELS[0]:
                if options:
                    raise APIError(u'No local alphabet discovery options.')
                result = get_alphabets()
                # Some versions expose alphabet indices rather than names.
            elif self.model == _MODELS[1]:
                url, transport = self._remote(options)
                if options:
                    raise APIError(u'Unsupported API options.')
                result = request_json(u'GET', url + '/get_alphabets_route/', {}, transport).get(u'alphabets')
            else:
                raise APIError(u'Select aaransia or 3aransia-api.')
            if not isinstance(result, dict):
                raise APIError(u'Invalid alphabet catalog.')
            return dict(result)
        except Exception as exc:
            set_error(self, exc)
            return {}

    def getAlphabetCodes(self, **kwargs):
        return list(self.getAlphabets(**kwargs))

    def _convert(self, text, source, target, options):
        if not hasattr(text, 'encode'):
            raise APIError(u'text must be a string.')
        if not hasattr(source, 'encode') or not source or not hasattr(target, 'encode') or not target:
            raise APIError(u'Specify valid alphabet codes.')
        universal = options.pop(u'universal', True if self.model == _MODELS[1] else False)
        if not isinstance(universal, bool):
            raise APIError(u'universal must be a boolean.')
        if self.model == _MODELS[0]:
            if options:
                raise APIError(u'Unsupported local transliteration options.')
            if not text.strip() or source == target:
                return text
            return require_text(transliterate(text, source=source, target=target, universal=universal))
        if self.model != _MODELS[1]:
            raise APIError(u'Select aaransia or 3aransia-api.')
        if not universal:
            raise APIError(u'The upstream API always uses universal=True.')
        url, transport = self._remote(options)
        if options:
            raise APIError(u'Unsupported remote transliteration options.')
        if not text.strip() or source == target:
            return text
        if '+' in text:
            raise APIError(u'The upstream API rewrites literal plus signs; use the local backend.')
        result = request_json(u'GET', url + '/transliteration_route/', {}, transport,
                              params={'text': text, u'source-language': source, u'target-language': target})
        return require_text(result.get(u'transliteration'))

    def transliterate(self, text, source, target, **kwargs):
        """
        Explicit native alphabet-code API (e.g. tn -> ar). Never semantic translation.
        """
        self.lastError = ''
        try:
            return self._convert(text, source, target, dict(kwargs))
        except Exception as exc:
            set_error(self, exc)
            return ''

    def translate(self, *args, **kwargs):
        self.lastError = ''
        try:
            options = options_for(self, args, kwargs)
            if not hasattr(self.languageSource, 'encode') or not hasattr(self.languageTarget, 'encode'):
                raise APIError(u'Specify source and target languages.')
            source, target = language_id(self.languageSource), language_id(self.languageTarget)

            def alphabet(code):
                base = code[:-5] if code.endswith(u'-Latn') else code
                if base not in _ALPHABETS:
                    raise APIError(u'Only Tunisian, Moroccan, Algerian and Libyan script pairs are mapped.')
                return base, _ALPHABETS[base] if code.endswith(u'-Latn') else 'ar'

            left, src = alphabet(source)
            right, dst = alphabet(target)
            if left != right:
                raise APIError(u'3aransia cannot translate between dialects; use an LLM.')
            return self._convert(self.text, src, dst, options)
        except Exception as exc:
            set_error(self, exc)
            return ''


ThreeAransiaPlugin = AaransiaPlugin
