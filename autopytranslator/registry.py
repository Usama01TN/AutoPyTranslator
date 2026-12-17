# coding=utf-8
"""
Use the providers (``autopytranslator/providers``) from the application.
The providers are ``TranslatorPlugin`` classes discovered in ``providers/plugins``. This module chooses one by
name, sets its model / API key / proxy / extra prompt, forwards the remaining options to the plugin, and turns the
plugin's "return '' and set lastError" convention into exceptions.
Defaults: provider ``deep_translator`` (DeepTranslatorPlugin), model ``google``.
"""
from __future__ import unicode_literals
from re import sub, search, MULTILINE
from collections import OrderedDict
from importlib import import_module
from os.path import isfile, join
from logging import getLogger
from threading import local
from time import sleep
import io

try:
    from .compat import string_types, to_text
    from .languages import resolve_language
    from .extras import install_hint
except:
    from compat import string_types, to_text
    from languages import resolve_language
    from extras import install_hint

__all__ = ['DEFAULT_PROVIDER', 'DEFAULT_MODEL', 'ProviderError', 'Provider', 'provider_ids', 'plugin_classes',
           'get_plugin_class', 'describe_providers', 'unavailable_providers', 'provider_id']
DEFAULT_PROVIDER = 'deep_translator'
DEFAULT_MODEL = 'google'
log = getLogger('autopytranslator')
_sleep = sleep  # replaced in tests
# ids shown to users (everything else is the lower-cased class name without "Plugin")
_DISPLAY = {'deeptranslator': 'deep_translator'}
_UNSET = object()
# plugins that import their package only when they translate, so discovery cannot see that it is missing:
# {provider id: module}
_LAZY_DEPENDENCIES = {'deep_translator': 'deep_translator'}
_IMPORT_ERRORS = ('ImportError', 'ModuleNotFoundError')
# plugin messages (always credential-safe) that mean "retrying or continuing is pointless"
_FATAL = ('api key required', 'http 401', 'http 402', 'http 403', 'failover exhausted', 'select a model',
          'unknown deep-translator provider', 'unknown translators provider', 'unknown translatepy provider',
          'official api endpoint', 'invalid api base url', 'use https', 'does not expose', 'api key')
_TRANSIENT = ('http 429', 'http 500', 'http 502', 'http 503', 'http 504')


class ProviderError(Exception):
    """
    A provider failed. kind: auth, config, rate_limit, server, network, unsupported, response, error.
    """

    def __init__(self, message, kind='error'):
        super(ProviderError, self).__init__(message)
        self.kind = kind


def _classify(message):
    low = message.lower()
    if any(token in low for token in ('http 429',)):
        return 'rate_limit'
    if any(token in low for token in ('http 500', 'http 502', 'http 503', 'http 504')):
        return 'server'
    if any(token in low for token in _FATAL):
        return 'auth' if ('key' in low or 'http 40' in low or 'failover' in low) else 'config'
    if 'network request failed' in low or 'connectionerror' in low or 'timeout' in low:
        return 'network'
    return 'error'


# --------------------------------------------------------------------------- #
# discovery
# --------------------------------------------------------------------------- #
def _providers_module():
    from . import providers
    return providers


def _norm(name):
    key = sub(r'[^a-z0-9]', '', name.lower())
    return key[:-6] if key.endswith('plugin') else key


def plugin_classes():
    """
    {provider id: plugin class} for every plugin that could be imported (alias names are merged).
    """
    module = _providers_module()
    result, seen = OrderedDict(), []
    classes = [module.AVAILABLE_PLUGINS[name] for name in sorted(module.AVAILABLE_PLUGINS)]
    for cls in sorted(classes, key=lambda c: c.__name__):
        if cls in seen:
            continue
        seen.append(cls)
        key = _norm(cls.__name__)
        result[_DISPLAY.get(key, key)] = cls
    return result


def provider_ids():
    return list(plugin_classes())


def _class_id(module_name):
    """
    The provider id a plugin will have once its dependencies are installed, read from its source file
    (class ArgosTranslatePlugin -> 'argostranslate') without importing it; falls back to the module name.
    """
    try:
        plugins = import_module('.plugins', package=_providers_module().__name__)
        for folder in plugins.__path__:
            path = join(folder, module_name + '.py')
            if isfile(path):
                with io.open(path, 'r', encoding='utf-8') as handle:
                    found = search(r'^class (\w+?)Plugin\(', handle.read(), MULTILINE)
                if found:
                    return _norm(found.group(1))
    except Exception:  # noqa: BLE001 - cosmetic only
        pass
    return _norm(module_name)


def unavailable_providers():
    """
    {provider id: reason} for plugins that exist but could not be imported (usually a missing dependency).
    """
    module = _providers_module()
    out = OrderedDict()
    for name in sorted(module.DISCOVERY_ERRORS):
        if name.endswith('plugin'):
            key = _class_id(name)
            out[_DISPLAY.get(key, key)] = module.DISCOVERY_ERRORS[name]
    return out


def _unavailable_aliases():
    """
    {normalized module id or class id: (provider id, reason)} so both spellings find a missing plugin.
    """
    module = _providers_module()
    out = {}
    for name, reason in module.DISCOVERY_ERRORS.items():
        if name.endswith('plugin'):
            pid = _class_id(name)
            for alias in (pid, _norm(name)):
                out[alias] = (pid, reason)
    return out


def get_plugin_class(name):
    key = _norm(name or DEFAULT_PROVIDER)
    classes = plugin_classes()
    for pid, cls in classes.items():
        if _norm(pid) == key or _norm(cls.__name__) == key:
            return cls
    missing = _unavailable_aliases()
    if key in missing:
        pid, reason = missing[key]
        hint = install_hint(pid)
        raise ProviderError("Provider '%s' is not available: %s%s" % (
            pid, reason, ' Install it with: %s' % hint if hint else ''), 'config')
    raise ProviderError("Unknown provider %r. Available: %s." % (name, ', '.join(classes) or 'none'), 'config')


def provider_id(cls):
    for pid, known in plugin_classes().items():
        if known is cls:
            return pid
    return _norm(cls.__name__)


def _lazy_dependency_error(pid):
    """
    The import error of a provider's lazily imported package, or '' when it is installed.
    """
    module = _LAZY_DEPENDENCIES.get(pid)
    if module:
        try:
            import_module(module)
        except ImportError as exc:
            return '%s: %s' % (type(exc).__name__, to_text(exc))
    return ''


def describe_providers():
    """
    One dict per provider, available or not (id, title, default model, env keys, base url, status).
    """
    rows = []
    for pid, cls in plugin_classes().items():
        try:
            model = cls().model or ''
        except Exception:  # noqa: BLE001
            model = ''
        doc = (cls.__doc__ or '').strip().splitlines()
        reason = _lazy_dependency_error(pid)
        rows.append({'id': pid, 'title': doc[0].strip() if doc else cls.__name__, 'model': model,
                     'env': list(getattr(cls, '_ENV_KEYS', ())), 'base_url': getattr(cls, '_BASE_URL', ''),
                     'available': not reason, 'reason': reason})
    for pid, reason in unavailable_providers().items():
        rows.append({'id': pid, 'title': '', 'model': '', 'env': [], 'base_url': '', 'available': False,
                     'reason': reason})
    return rows


# --------------------------------------------------------------------------- #
# the provider used by the engine
# --------------------------------------------------------------------------- #
class Provider(object):
    """
    A configured provider: plugin class + model + options. Thread safe (one plugin instance per thread).
    :param name: provider id, e.g. 'deep_translator', 'agentrouter', 'openrouter', 'gemini' (default: deep_translator)
    :param model: model of the provider (default: the plugin's own default, 'google' for deep_translator)
    :param options: provider options, forwarded to the plugin's translate() (temperature, max_tokens, base_url,
                    timeout, region, ...). 'extra_prompt', 'api_key' and 'retries' are handled here.
    :param api_key: API key (or set the provider's environment variable)
    :param proxy: proxy URL (http/https)
    """

    def __init__(self, name=None, model=None, options=None, api_key=None, proxy=None):
        self.cls = get_plugin_class(name or DEFAULT_PROVIDER)
        self.id = provider_id(self.cls)
        opts = dict(options or {})
        self.api_key = api_key or opts.pop('api_key', None)
        self.proxy = proxy or None
        self.extra_prompt = opts.pop('extra_prompt', opts.pop('extraPrompt', None))
        self.retries = int(opts.pop('retries', 2))
        self.options = opts
        self._requested_model = model or None
        self._local = local()
        self._codes = _UNSET
        self.model = model or self._new_plugin().model

    # -- plugin instances ---------------------------------------------------- #
    def _new_plugin(self):
        plugin = self.cls()
        if self._requested_model:
            plugin.model = self._requested_model
        if self.api_key:
            plugin.apiKeys = [self.api_key]
        if self.proxy:
            plugin.proxyList = [{'http': self.proxy, 'https': self.proxy}]
        if self.extra_prompt:
            plugin.extraPrompt = self.extra_prompt
        return plugin

    def _plugin(self):
        plugin = getattr(self._local, 'plugin', None)
        if plugin is None:
            plugin = self._local.plugin = self._new_plugin()
        return plugin

    def label(self):
        return '%s:%s' % (self.id, self.model) if self.model else self.id

    def close(self):
        self._local = local()

    @property
    def name(self):
        return self.id

    @property
    def kind(self):
        """
        'llm' for chat-model providers (they receive whole texts and handle placeholders themselves).
        """
        return 'llm' if hasattr(self.cls, '_BASE_URL') else 'mt'

    # -- capabilities --------------------------------------------------------- #
    def list_models(self):
        plugin = self._new_plugin()
        refresh = getattr(plugin, 'refreshModels', None)
        models = []
        if callable(refresh):
            allowed = ('base_url', 'timeout', 'proxies', 'http_referer', 'app_title')
            kwargs = dict((k, v) for k, v in self.options.items() if k in allowed)
            try:
                models = refresh(**kwargs) if kwargs else refresh()
            except TypeError:
                models = refresh()
            if plugin.lastError:
                raise ProviderError(to_text(plugin.lastError), _classify(to_text(plugin.lastError)))
        return [to_text(m) for m in (models or plugin.models or [])]

    def list_languages(self):
        """
        Language codes the model supports, or None when any language is accepted / unknown.
        """
        if self._codes is _UNSET:
            codes = None
            if callable(getattr(self.cls, 'refreshLanguages', None)):
                # Engines validate the language pair when they are built (MyMemory rejects the default target
                # 'en'), so try the engine's defaults first and then a few pairs that are valid for most engines.
                for pair in ((None, None), ('en', 'fr'), ('en-GB', 'fr-FR'), ('auto', 'en-GB'), ('english', 'french')):
                    for kwargs in (self.options, {}):
                        plugin = self._new_plugin()
                        if pair[0]:
                            plugin.languageSource, plugin.languageTarget = pair
                        try:
                            plugin.lastError = ''
                            found = plugin.refreshLanguages(**kwargs)
                        except Exception:  # noqa: BLE001 - discovery is best effort
                            continue
                        if found and not plugin.lastError:
                            codes = found
                            break
                    if codes:
                        break
            self._codes = [to_text(c) for c in codes] if codes else None
        return self._codes

    def _resolve(self, code):
        codes = self.list_languages()
        if not codes or code == 'auto':
            return code
        resolved = resolve_language(code, codes)
        if resolved is None:
            hint = ''
            if code.split('-')[0] in ('aeb', 'ary', 'arq', 'ayl', 'arz', 'apc', 'afb', 'acm', 'mey', 'apd'):
                hint = ' Arabic dialects need an LLM provider (e.g. --provider openrouter or agentrouter).'
            raise ProviderError('Language %r is not supported by %s.%s' % (code, self.label(), hint), 'unsupported')
        return resolved

    # -- translation ----------------------------------------------------------- #
    def translate(self, text, source, target):
        """
        Translate one string, or raise ProviderError.
        """
        attempt = 0
        while True:
            try:
                return self._once(text, source, target)
            except ProviderError as exc:
                # A dropped connection may follow a paid request, so only free classic engines are resent.
                again = ('rate_limit', 'server') + (('network',) if self.kind == 'mt' else ())
                if exc.kind not in again or attempt >= self.retries:
                    raise
                _sleep(min(2 ** attempt, 30))
                attempt += 1

    def _with_install_hint(self, message):
        hint = install_hint(self.id)
        return '%s Missing package? Install it with: %s' % (message.rstrip('.') + '.', hint) if hint else message

    def _once(self, text, source, target):
        src, tgt = self._resolve(source), self._resolve(target)
        plugin = self._plugin()
        plugin.lastError = ''
        try:
            result = plugin.translate(text, src, tgt, **dict(self.options))
        except ImportError as exc:  # the provider's package is not installed
            raise ProviderError(self._with_install_hint('%s: %s' % (type(exc).__name__, to_text(exc))), 'config')
        except Exception as exc:  # noqa: BLE001 - plugins normally report through lastError
            raise ProviderError('%s: %s' % (type(exc).__name__, to_text(exc)), 'error')
        error = to_text(plugin.lastError or '')
        if error.startswith(_IMPORT_ERRORS):  # plugins report a missing package through lastError
            raise ProviderError(self._with_install_hint(error), 'config')
        if error:
            raise ProviderError(error, _classify(error))
        if not isinstance(result, string_types) or (text.strip() and not result.strip()):
            raise ProviderError('%s returned no translation.' % self.label(), 'response')
        return to_text(result)
