# coding=utf-8
"""
Configuration: which provider / model / options to use.
Precedence (highest first)::
    explicit argument or command-line flag
    environment   AUTOPYTRANSLATOR_PROVIDER, AUTOPYTRANSLATOR_MODEL
    config file   autopytranslator.json (or .toml when a TOML parser is installed)
    defaults      provider "deep_translator", model "google"
Config file (JSON)::
    {
      "provider": "agentrouter",
      "model": "gpt-5",
      "source": "en",
      "targets": ["ar", "fr"],
      "fallbacks": ["deep_translator:google"],
      "providers": {
        "agentrouter": {"model": "gpt-5", "temperature": 0.1, "extra_prompt": "Use a friendly tone."},
        "deep_translator": {"model": "mymemory"}
      }
    }
API keys belong in environment variables (AGENTROUTER_API_KEY, OPENROUTER_API_KEY ...), not in this file.
"""
from __future__ import unicode_literals
from os.path import isfile, expanduser, join
from os import getcwd, environ
from json import loads
import io

try:
    from .registry import DEFAULT_PROVIDER, Provider, ProviderError, get_plugin_class, provider_id
    from .compat import string_types, to_text
except:
    from registry import DEFAULT_PROVIDER, Provider, ProviderError, get_plugin_class, provider_id
    from compat import string_types, to_text

__all__ = ['ProviderChoice', 'find_config', 'load_config', 'resolve_choice', 'parse_option_pairs', 'build_providers',
           'parse_spec', 'CONFIG_NAMES']
CONFIG_NAMES = ('autopytranslator.json', 'autopytranslator.toml')
_SECRET_NAMES = ('api_key', 'secret_key', 'appkey')


def _toml_loader():
    for name in ('tomllib', 'tomli', 'toml'):
        try:
            module = __import__(name)
            return module.loads
        except ImportError:
            continue
    return None


class ProviderChoice(object):
    """
    Which provider, model and options were chosen.
    """

    def __init__(self, provider=DEFAULT_PROVIDER, model=None, options=None):
        self.provider, self.model, self.options = provider, model, dict(options or {})

    def label(self):
        return '%s:%s' % (self.provider, self.model) if self.model else self.provider

    def safe_options(self):
        """
        Options with secrets hidden (for display).
        """
        return dict((k, '***' if k in _SECRET_NAMES else v) for k, v in self.options.items())


def find_config(explicit=None, cwd=None):
    if explicit:
        if not isfile(explicit):
            raise ProviderError('Config file not found: %s' % explicit, 'config')
        return explicit
    base = cwd or getcwd()
    candidates = [join(base, name) for name in CONFIG_NAMES]
    candidates.append(join(expanduser('~'), '.config', 'autopytranslator', 'config.json'))
    for candidate in candidates:
        if isfile(candidate):
            return candidate
    return None


def load_config(path=None):
    """
    Load the config file (explicit path, ./autopytranslator.json, or the user config); {} when there is none.
    """
    found = find_config(path)
    if found is None:
        return {}
    try:
        with io.open(found, 'r', encoding='utf-8-sig') as handle:
            text = handle.read()
        if found.endswith('.toml'):
            loader = _toml_loader()
            if loader is None:
                raise ProviderError('Reading TOML needs Python 3.11+ or `pip install tomli`; '
                                    'use autopytranslator.json instead.', 'config')
            data = loader(text)
        else:
            data = loads(text)
    except (IOError, OSError, ValueError) as exc:
        raise ProviderError('Cannot read config %s: %s' % (found, exc), 'config')
    if not isinstance(data, dict):
        raise ProviderError('Config %s must contain an object/table.' % found, 'config')
    data['_path'] = found
    return data


def _guess(value):
    """
    CLI option values: numbers, booleans and JSON become typed values, anything else stays text.
    """
    if not isinstance(value, string_types):
        return value
    try:
        return loads(value)
    except ValueError:
        return value


def parse_option_pairs(pairs):
    """
    ['temperature=0.2', 'extra_prompt=Be formal'] -> {'temperature': 0.2, 'extra_prompt': 'Be formal'}
    """
    options = {}
    for pair in pairs or ():
        key, sep, value = to_text(pair).partition('=')
        if not sep or not key.strip():
            raise ProviderError('Invalid option %r; use KEY=VALUE.' % (pair,), 'config')
        options[key.strip().replace('-', '_')] = _guess(value)
    return options


def resolve_choice(provider=None, model=None, options=None, config=None, env=None):
    """
    Combine arguments, environment, config and defaults into one ProviderChoice.
    """
    env = environ if env is None else env
    config = config or {}
    name = provider or env.get('AUTOPYTRANSLATOR_PROVIDER') or config.get('provider') or DEFAULT_PROVIDER
    cls = get_plugin_class(name)
    canonical = provider_id(cls)
    tables = config.get('providers') or {}
    table = {}
    for key, value in tables.items():
        if isinstance(value, dict):
            try:
                if get_plugin_class(key) is cls:
                    table = value
            except ProviderError:
                continue
    config_provider = config.get('provider')
    top_applies = (not provider and not env.get('AUTOPYTRANSLATOR_PROVIDER')) or \
                  (config_provider is not None and _same_provider(config_provider, cls))
    chosen_model = (model or env.get('AUTOPYTRANSLATOR_MODEL') or table.get('model')
                    or (config.get('model') if top_applies else None) or None)
    merged = dict((k, v) for k, v in table.items() if k != 'model')
    merged.update(options or {})
    return ProviderChoice(canonical, chosen_model, merged)


def _same_provider(name, cls):
    try:
        return get_plugin_class(name) is cls
    except ProviderError:
        return False


def parse_spec(spec):
    """
    'provider[:model]' (used by --fallback) -> (provider, model or None).
    """
    name, _, model = to_text(spec).partition(':')
    if not name.strip():
        raise ProviderError(u'Invalid provider spec %r; use provider or provider:model.' % (spec,), 'config')
    return name.strip(), (model.strip() or None)


def _make(choice):
    options = dict(choice.options)
    proxy = options.pop('proxy', None)
    provider = Provider(choice.provider, choice.model, options, proxy=proxy)
    if 'timeout' in provider.options and provider.kind == 'mt':
        provider.options.pop('timeout')  # classic engines have their own timeouts
    return provider


def build_providers(choice, fallbacks=(), config=None):
    """
    The primary provider followed by the fallback providers.
    """
    providers = [_make(choice)]
    for spec in fallbacks:
        name, model = parse_spec(spec)
        providers.append(_make(resolve_choice(provider=name, model=model, config=config, env={})))
    return providers
