# coding=utf-8
"""
Install extras: which pip packages each translation provider needs.
    pip install autopytranslator                    # core only (requests) - the HTTP/LLM gateways work
    pip install "autopytranslator[ctranslate2]"     # + ctranslate2 and sentencepiece
    pip install "autopytranslator[deep-translator]" # + deep-translator (the default provider)
    pip install "autopytranslator[ctranslate2,ollama]"
    pip install "autopytranslator[all]"             # every provider (except tunbert: it pulls in torch)
This file is plain data with no imports, so setup.py can read it before the package's dependencies exist, and the
registry can use it to tell the user what to install when a provider is missing.
"""
from __future__ import unicode_literals

# extra name -> requirements. Markers keep an extra installable on old Pythons (the package itself supports 2.7).
PROVIDER_EXTRAS = {
    # classic / offline machine translation
    'deep-translator': ['deep-translator; python_version >= "3.7"'],
    'ctranslate2': ['ctranslate2; python_version >= "3.6"', 'sentencepiece'],
    'argostranslate': ['argostranslate; python_version >= "3.5"'],
    'translatepy': ['translatepy; python_version >= "3.2"'],
    'translators': ['translators; python_version >= "3.6"'],
    'translatorai': ['translatorai; python_version >= "3.8"'],
    'aaransia': ['aaransia'],
    'libretranslate': ['requests'],
    'tunisiancorpus': ['huggingface-hub; python_version >= "3.6"', 'pyarrow'],
    # LLM chat gateways (plain HTTP through requests)
    'agentrouter': ['requests'],
    'gemini': ['requests'],
    'nvidia': ['requests'],
    'omniroute': ['requests'],
    'openrouter': ['requests'],
    'ollama': ['ollama; python_version >= "3.8"', 'httpx; python_version >= "3.8"'],
    # local dialect classifier (not a translation provider); torch is large, so `all` leaves it out
    'tunbert': ['transformers; python_version >= "3.8"', 'torch; python_version >= "3.8"'],
}
# extras that are not installed by `all`
HEAVY_EXTRAS = ('tunbert',)
# provider id (as shown by `autopytranslator providers`) -> extra name
PROVIDER_EXTRA = {
    'deep_translator': 'deep-translator', 'ctranslate2': 'ctranslate2', 'argostranslate': 'argostranslate',
    'translatepy': 'translatepy', 'translators': 'translators', 'translatorai': 'translatorai',
    'aaransia': 'aaransia', 'libretranslate': 'libretranslate', 'tunisiancorpus': 'tunisiancorpus',
    'agentrouter': 'agentrouter', 'gemini': 'gemini', 'nvidia': 'nvidia', 'omniroute': 'omniroute',
    'openrouter': 'openrouter', 'ollama': 'ollama',
}
# other spellings that also work: pip install "autopytranslator[argos-translate]"
ALIASES = {
    'deeptranslator': 'deep-translator',
    'argos-translate': 'argostranslate',
    'tunisian-corpus': 'tunisiancorpus',
    'libretrans': 'libretranslate',
}


def build_extras():
    """
    The ``extras_require`` mapping for setup.py: one extra per provider, their aliases, ``all`` and ``dev``.
    ``optional`` is the 1.x name of ``all`` and is kept so existing install commands still work.
    """
    extras = dict((name, list(requirements)) for name, requirements in PROVIDER_EXTRAS.items())
    for alias, name in ALIASES.items():
        extras[alias] = list(PROVIDER_EXTRAS[name])
    everything = []
    for name in sorted(PROVIDER_EXTRAS):
        if name not in HEAVY_EXTRAS:
            everything.extend(requirement for requirement in PROVIDER_EXTRAS[name] if requirement not in everything)
    extras['all'] = everything
    extras['optional'] = list(everything)
    extras['dev'] = ['pytest', 'mock; python_version < "3.3"']
    return extras


def extra_for(provider):
    """
    The extra that installs a provider, or None when the provider needs nothing beyond the core install.
    """
    return PROVIDER_EXTRA.get(provider)


def install_hint(provider):
    """
    The pip command that installs a provider, e.g. ``pip install "autopytranslator[ctranslate2]"``.
    """
    extra = extra_for(provider)
    return 'pip install "autopytranslator[%s]"' % extra if extra else ''
