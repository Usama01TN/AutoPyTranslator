# coding=utf-8
"""
OmniRoute (cheaper-inference) gateway translation plugin.
"""
from os.path import dirname
from sys import path

if dirname(__file__) not in path:
    path.append(dirname(__file__))
if dirname(dirname(__file__)) not in path:
    path.append(dirname(dirname(__file__)))

try:
    from ._llmapi import chat_translate, chat_models, llm_languages
    from ..translatorplugin import TranslatorPlugin
except:
    from _llmapi import chat_translate, chat_models, llm_languages
    from translatorplugin import TranslatorPlugin


class OmniRoutePlugin(TranslatorPlugin):
    """
    Translate through a running OmniRoute OpenAI-compatible gateway.
    """
    _BASE_URL = 'http://localhost:20128/v1'
    _ENV_KEYS = (u'OMNIROUTE_API_KEY',)

    def getLanguages(self, model=''):
        """
        Include regional Arabic dialects in the model's prompt-supported language choices.
        :param model: str | unicode
        :return: list[str | unicode]
        """
        return llm_languages(self, super(OmniRoutePlugin, self).getLanguages(), model)

    def translate(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        :return: str | unicode
        """
        return chat_translate(self, args, kwargs, self._BASE_URL, self._ENV_KEYS, allow_custom=True, key_required=False)

    def refreshModels(self, **kwargs):
        """
        :param kwargs: any
        :return: list[str | unicode]
        """
        return chat_models(self, kwargs, self._BASE_URL, self._ENV_KEYS, allow_custom=True, key_required=False)
