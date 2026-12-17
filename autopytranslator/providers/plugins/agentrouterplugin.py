# coding=utf-8
"""
AgentRouter (https://agentrouter.org/) API translation plugin.
AgentRouter is an OpenAI-compatible gateway. Get a key at https://agentrouter.org/console/token and pass it
with apiKeys / api_key, or export AGENTROUTER_API_KEY (AGENT_ROUTER_TOKEN is accepted as well).
The plugin identifies itself as a normal HTTP client and does not imitate other tools. If the gateway answers
HTTP 403 for a valid key, it may restrict which API clients can use it: check AgentRouter's terms or support.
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


class AgentRouterPlugin(TranslatorPlugin):
    """
    Translate using AgentRouter's OpenAI-compatible chat API.
    """
    _BASE_URL = u'https://agentrouter.org/v1'
    _ENV_KEYS = (u'AGENTROUTER_API_KEY', u'AGENT_ROUTER_TOKEN')

    def getLanguages(self, model=''):
        """
        Include regional Arabic dialects in the model's prompt-supported language choices.
        :param model: str | unicode
        :return: list[str | unicode]
        """
        return llm_languages(self, super(AgentRouterPlugin, self).getLanguages(), model)

    def translate(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        :return: str | unicode
        """
        return chat_translate(self, args, kwargs, self._BASE_URL, self._ENV_KEYS)

    def refreshModels(self, **kwargs):
        """
        :param kwargs: any
        :return: list[str | unicode]
        """
        return chat_models(self, kwargs, self._BASE_URL, self._ENV_KEYS, key_required=False)
