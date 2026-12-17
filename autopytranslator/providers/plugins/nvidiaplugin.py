# coding=utf-8
"""
NVIDIA API (https://build.nvidia.com/) translation plugin.
NVIDIA hosts its models behind an OpenAI-compatible endpoint. Create a key at
https://build.nvidia.com/settings/api-keys (it starts with nvapi-) and pass it with apiKeys / api_key, or export
NVIDIA_API_KEY.
The default model is nvidia/nemotron-3-ultra-550b-a55b; any other model of the catalog works with
model='vendor/model-name' (see refreshModels()).
Nemotron 3 models think before they answer, which a translation does not need and which costs time and tokens. Unless
you pass chat_template_kwargs or reasoning_effort yourself, the plugin therefore sends
chat_template_kwargs={'enable_thinking': False} to them. To think again:
chat_template_kwargs={'enable_thinking': True}.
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


class NvidiaPlugin(TranslatorPlugin):
    """
    Translate using NVIDIA's OpenAI-compatible chat API.
    """
    _BASE_URL = u'https://integrate.api.nvidia.com/v1'
    _ENV_KEYS = (u'NVIDIA_API_KEY',)
    _DEFAULT_MODEL = u'nvidia/nemotron-3-ultra-550b-a55b'

    def __init__(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        """
        super(NvidiaPlugin, self).__init__(*args, **kwargs)
        if not self.model:
            self.model = self._DEFAULT_MODEL

    def getLanguages(self, model=''):
        """
        Include regional Arabic dialects in the model's prompt-supported language choices.
        :param model: str | unicode
        :return: list[str | unicode]
        """
        return llm_languages(self, super(NvidiaPlugin, self).getLanguages(), model)

    def translate(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        :return: str | unicode
        """
        model = kwargs.get(u'model') or self.model or u''
        native = kwargs.get(u'translateKwargs')
        given = set(kwargs).union(native if isinstance(native, dict) else ())
        if u'nemotron-3' in model.lower() and not given.intersection((u'chat_template_kwargs', u'reasoning_effort')):
            kwargs[u'chat_template_kwargs'] = {u'enable_thinking': False}
        return chat_translate(self, args, kwargs, self._BASE_URL, self._ENV_KEYS)

    def refreshModels(self, **kwargs):
        """
        :param kwargs: any
        :return: list[str | unicode]
        """
        return chat_models(self, kwargs, self._BASE_URL, self._ENV_KEYS, key_required=False)
