# coding=utf-8
"""
AutoTranslate: translate strings inside your own application at runtime.
    from autopytranslator import AutoTranslate
    tr = AutoTranslate(language_dir="languages", target_language="fr")      # deep_translator / google
    print(tr.translate("Welcome to my program"))
    # choose another provider, model and options
    tr = AutoTranslate(target_language="ar", provider="agentrouter", model="gpt-5",
                       provider_options={"temperature": 0.1})
Lookup order for each string: the catalog ``languages/<lang>.json`` first, then (if ``auto_translate`` is on) the
provider; new translations are saved to the catalog so the network is used once per string. Translation problems
never crash your app: the original text is returned and the reason is kept in ``last_error`` (use ``strict=True``
to raise instead).
"""
from __future__ import unicode_literals
from collections import OrderedDict
from os.path import isfile, join
from logging import getLogger
from threading import RLock
from json import loads

try:
    from .compat import json_dumps, makedirs, read_text_file, string_types, to_text, write_bytes_atomic
    from .catalog import Catalog, CatalogError, list_catalogs
    from .languages import language_name, normalize_code
    from .config import build_providers, resolve_choice
    from .engine import TranslationEngine
    from .registry import ProviderError
except:
    from compat import json_dumps, makedirs, read_text_file, string_types, to_text, write_bytes_atomic
    from catalog import Catalog, CatalogError, list_catalogs
    from languages import language_name, normalize_code
    from config import build_providers, resolve_choice
    from engine import TranslationEngine
    from registry import ProviderError

__all__ = ['AutoTranslate']
log = getLogger('autopytranslator')
_SECRET_KEYS = ('api_key', 'secret_key', 'appkey')
_LEGACY_ENGINES = ('google', 'mymemory', 'pons', 'linguee', 'libre', 'deepl', 'microsoft', 'qcri', 'yandex', 'papago',
                   'baidu', 'chatgpt')


class AutoTranslate(object):
    """
    AutoTranslate class.
    """

    def __init__(self, text=None, source_language=None, target_language=None, language_dir='languages',
                 provider=None, model=None, provider_options=None, fallbacks=(), auto_translate=True, save=True,
                 strict=False, load_settings=True, **legacy):
        # AutoPyTranslator 1.x argument names, kept so that existing applications keep working.
        source_language = source_language or legacy.pop('transFrom', None)
        target_language = target_language or legacy.pop('transTo', None)
        platform = legacy.pop('platform', None)
        options = dict(provider_options or {})
        if legacy.get('apiKey'):
            options.setdefault('api_key', legacy['apiKey'])
        proxies = legacy.get('proxies')
        if proxies:
            if isinstance(proxies, dict):
                proxies = proxies.get('https') or proxies.get('http')
            options.setdefault('proxy', proxies)
        if legacy.get('lngDir'):
            language_dir = join(legacy['lngDir'], 'languages')
        if 'createJsonFile' in legacy:
            save = bool(legacy['createJsonFile'])
        if platform and not provider:
            name = to_text(platform)
            engine = name.lower().replace('translator', '')
            if engine in _LEGACY_ENGINES:
                provider, model = 'deep_translator', model or engine
            else:
                provider = name
        self.text = text
        self.language_dir = language_dir
        self.auto_translate = auto_translate
        self.save = save
        self.strict = strict
        self.fallbacks = list(fallbacks)
        self.last_error = ''
        self._lock = RLock()
        self._catalogs = {}
        self._engine = None
        self._failed = set()
        settings = self._read_settings() if load_settings else {}
        self.source_language = normalize_code(source_language or settings.get('source_language') or 'en')
        self.target_language = normalize_code(
            target_language or settings.get('selected_language') or self.source_language)
        saved = settings.get('options') if isinstance(settings.get('options'), dict) else {}
        merged = dict(saved)
        merged.update(options)
        self._choice = resolve_choice(provider or settings.get('provider'),
                                      model or (None if provider else settings.get('model')), merged)

    # ------------------------------------------------------------------ #
    # settings file (<language_dir>/default.json)
    # ------------------------------------------------------------------ #
    @property
    def settings_path(self):
        """
        :return: str | unicode
        """
        return join(self.language_dir, 'default.json')

    def _read_settings(self):
        path = self.settings_path
        if not isfile(path):
            return {}
        try:
            data = loads(read_text_file(path))
        except (IOError, OSError, ValueError):
            log.warning('Ignoring unreadable settings file %s', path)
            return {}
        if not isinstance(data, dict):
            return {}
        legacy = {'defaultLanguage': 'source_language', 'selectedLanguage': 'selected_language',
                  'platform': 'provider'}  # Keys written by AutoPyTranslator 1.x
        for old, new in legacy.items():
            if old in data and new not in data:
                data[new] = data[old]
        if data.get('provider') and not isinstance(data.get('model'), string_types):
            name = to_text(data['provider'])
            if name.lower().replace('translator', '') in _LEGACY_ENGINES:
                data['model'], data['provider'] = name.lower().replace('translator', ''), 'deep_translator'
        data.pop('apiKey', None)
        return data

    def save_settings(self):
        """
        Persist language, provider and model choice (never API keys).
        """
        makedirs(self.language_dir)
        data = OrderedDict(self._read_settings())
        for key, value in (('source_language', self.source_language), ('selected_language', self.target_language),
                           ('provider', self._choice.provider), ('model', self._choice.model),
                           ('options', dict((k, v) for k, v in self._choice.options.items() if k not in _SECRET_KEYS))):
            data[key] = value
        write_bytes_atomic(self.settings_path, (json_dumps(data) + '\n').encode('utf-8'))

    def set_property(self, key, value):
        """
        Set one settings entry (selected_language, provider, model ...) and save it.
        """
        aliases = {'selectedLanguage': 'selected_language', 'defaultLanguage': 'source_language',
                   'platform': 'provider'}
        key = aliases.get(key, key)
        if key in _SECRET_KEYS or key == 'apiKey':
            raise ValueError('API keys are not stored in settings; use environment variables.')
        if key == 'selected_language':
            self.set_language(value)
        elif key == 'source_language':
            self.source_language = normalize_code(value)
        elif key == 'provider':
            self.set_provider(value)
        elif key == 'model':
            self.set_provider(self._choice.provider, value, self._choice.options)
        else:
            raise KeyError('Unknown setting %r.' % (key,))
        self.save_settings()

    # ------------------------------------------------------------------ #
    # choosing language / provider / model
    # ------------------------------------------------------------------ #
    def set_language(self, language):
        self.target_language = normalize_code(language)

    def set_provider(self, provider, model=None, options=None):
        """
        Switch provider, model and options (the model defaults to the provider's default).
        """
        with self._lock:
            self._choice = resolve_choice(provider, model, options, env={})
            self._close_engine()
            self._failed.clear()

    @property
    def provider_choice(self):
        return self._choice

    def _get_engine(self):
        with self._lock:
            if self._engine is None:
                self._engine = TranslationEngine(build_providers(self._choice, self.fallbacks),
                                                 self.source_language)
            return self._engine

    def _close_engine(self):
        if self._engine is not None:
            self._engine.close()
            self._engine = None

    def close(self):
        with self._lock:
            self._close_engine()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ------------------------------------------------------------------ #
    # catalogs
    # ------------------------------------------------------------------ #
    def _catalog(self, language):
        with self._lock:
            if language not in self._catalogs:
                self._catalogs[language] = Catalog.open(self.language_dir, language)
            return self._catalogs[language]

    def update(self):
        """
        Re-read settings and catalogs from disk (e.g. after editing the files by hand).
        """
        with self._lock:
            self._catalogs.clear()
            self._failed.clear()
            settings = self._read_settings()
            if settings.get('selected_language'):
                self.target_language = normalize_code(settings['selected_language'])

    # ------------------------------------------------------------------ #
    # translating
    # ------------------------------------------------------------------ #
    def translate(self, text=None, target_language=None):
        """
        Translate text into the current (or given) language; falls back to the original text.
        """
        text = to_text(text if text is not None else (self.text or ''))
        target = normalize_code(target_language) if target_language else self.target_language
        if not text.strip() or target == self.source_language:
            return text
        try:
            catalog = self._catalog(target)
            cached = catalog.get(text)
            if cached:
                return cached
            if not self.auto_translate or (target, text) in self._failed:
                return text
            result = self._get_engine().translate_many([text], target)[text]
            if not result.ok:
                raise ProviderError(result.error or 'translation failed')
            if self.save:
                catalog.set(text, result.text)
                catalog.save()
            else:
                catalog.data[text] = result.text
            self.last_error = ''
            return result.text
        except (ProviderError, CatalogError, ValueError, OSError, IOError) as exc:
            self.last_error = to_text(exc)
            self._failed.add((target, text))
            if self.strict:
                raise
            log.warning('Could not translate %r to %s: %s', text[:40], target, exc)
            return text

    __call__ = translate

    def translate_many(self, texts, target_language=None):
        """
        Translate several strings; every string is looked up in (and saved to) the catalog.
        """
        items = [to_text(t) for t in texts]
        target = normalize_code(target_language) if target_language else self.target_language
        if target == self.source_language:
            return items
        catalog = self._catalog(target)
        missing = [t for t in catalog.pending(items) if t.strip() and (target, t) not in self._failed]
        if missing and self.auto_translate:
            try:
                results = self._get_engine().translate_many(missing, target)
                for text, result in results.items():
                    if result.ok:
                        catalog.set(text, result.text)
                    else:
                        self.last_error = result.error or ''
                        self._failed.add((target, text))
                if self.save:
                    catalog.save()
            except (ProviderError, ValueError, OSError, IOError) as exc:
                self.last_error = to_text(exc)
                if self.strict:
                    raise
        return [catalog.get(t) or t for t in items]

    # ------------------------------------------------------------------ #
    # information
    # ------------------------------------------------------------------ #
    def current_language(self):
        return {self.target_language: language_name(self.target_language)}

    def default_language(self):
        return {self.source_language: language_name(self.source_language)}

    def available_languages(self):
        """
        Languages that have a catalog file in language_dir.
        """
        return dict((code, language_name(code)) for code in list_catalogs(self.language_dir))

    # Method and attribute names used by AutoPyTranslator 1.x.
    setTranslationTo = set_language
    setProperty = set_property
    currentLanguage = current_language
    defaultLanguage = default_language
    definedLanguages = available_languages

    @property
    def translateTo(self):
        return self.target_language

    @translateTo.setter
    def translateTo(self, language):
        self.set_language(language)

    @property
    def createJsonFile(self):
        return self.save

    @createJsonFile.setter
    def createJsonFile(self, value):
        self.save = bool(value)
