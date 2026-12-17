# coding=utf-8
"""
AutoPyTranslator - translate Python apps and projects automatically, with the provider of your choice.
    from autopytranslator import AutoTranslate
    tr = AutoTranslate(target_language="fr")          # deep_translator / google by default
    print(tr.translate("Welcome to my program"))
Choose another provider, model and options:
    tr = AutoTranslate(target_language="ar", provider="agentrouter", model="gpt-5")
Works on Python 2.7 and Python 3.
"""
from __future__ import absolute_import
from logging import getLogger, NullHandler

try:
    from .registry import DEFAULT_MODEL, DEFAULT_PROVIDER, Provider, ProviderError, provider_ids
    from .AutoPyTranslator import AutoTranslate
    from .engine import TranslationEngine
    from .version import __version__
except:
    from registry import DEFAULT_MODEL, DEFAULT_PROVIDER, Provider, ProviderError, provider_ids
    from AutoPyTranslator import AutoTranslate
    from engine import TranslationEngine
    from version import __version__

# A library must not configure logging, but Python 2 complains when a logger has no handler at all.
getLogger('autopytranslator').addHandler(NullHandler())
__all__ = ['__version__', 'AutoTranslate', 'TranslationEngine', 'Provider', 'ProviderError', 'provider_ids',
           'DEFAULT_PROVIDER', 'DEFAULT_MODEL']
