# coding=utf-8
"""
Language helpers: canonical codes, names, and mapping a code onto what a translation engine really supports.
Arabic dialect codes (aeb, ary, ar-SY, aeb-Latn, ...) and their aliases come from the providers' own table,
so there is a single source of truth for them.
"""
from __future__ import unicode_literals
from re import compile

try:
    from .countryLanguage import languages as LANGUAGES
    from .compat import string_types
except:
    from countryLanguage import languages as LANGUAGES
    from compat import string_types

__all__ = ['LANGUAGES', 'normalize_code', 'language_name', 'resolve_language', 'all_codes', 'dialect_codes']
_NAME_TO_CODE = {}
for _code, _name in LANGUAGES.items():
    _NAME_TO_CODE.setdefault(_name.lower(), _code)
for _alias, _code in {
    'chinese simplified': 'zh-CN', 'chinese traditional': 'zh-TW', 'brazilian portuguese': 'pt-BR',
    'flemish': 'nl', 'castilian': 'es', 'farsi': 'fa', 'mandarin': 'zh', 'norwegian bokmal': 'nb',
}.items():
    _NAME_TO_CODE.setdefault(_alias, _code)
_LOWER_CODES = dict((k.lower(), k) for k in LANGUAGES)
_CODE_RE = compile(r'^[A-Za-z]{2,3}([-_][A-Za-z0-9]{2,8}){0,2}$')
# Codes some engines (notably Google) still use for historical reasons.
# Regional variant to prefer when an engine only offers regional codes and the caller asked for the bare language.
_PREFERRED = {
    'en': ('en-GB', 'en-US'), 'ar': ('ar-SA',), 'pt': ('pt-PT', 'pt-BR'), 'zh': ('zh-CN',), 'es': ('es-ES', 'es-MX'),
    'sv': ('sv-SE',), 'da': ('da-DK',), 'el': ('el-GR',), 'he': ('he-IL',), 'ja': ('ja-JP',), 'ko': ('ko-KR',),
    'cs': ('cs-CZ',), 'uk': ('uk-UA',), 'vi': ('vi-VN',), 'hi': ('hi-IN',), 'fa': ('fa-IR',), 'ur': ('ur-PK',),
    'bn': ('bn-BD', 'bn-IN'), 'et': ('et-EE',), 'sl': ('sl-SI',), 'sq': ('sq-AL',), 'ms': ('ms-MY',),
}
_LEGACY = {'he': ('iw',), 'jv': ('jw',), 'fil': ('tl',), 'nb': ('no',), 'yi': ('ji',)}


def _llm():
    """
    The providers' dialect helpers (imported lazily; they need the ``requests`` package).
    """
    try:
        from .providers.plugins import _llmapi
        return _llmapi
    except Exception:  # pragma: no cover - broken installs only
        return None


def dialect_codes():
    """
    Arabic dialect codes understood by the LLM providers (e.g. 'aeb', 'aeb-Latn', 'ary', ...).
    """
    module = _llm()
    return list(getattr(module, 'DIALECT_LANGUAGE_CODES', ())) if module else []


def all_codes():
    return list(LANGUAGES) + dialect_codes()


def _canonical(low):
    parts = low.split('-')
    out = [parts[0]]
    for part in parts[1:]:
        if len(part) == 4 and part.isalpha():
            out.append(part.title())  # script, e.g. Latn
        elif (len(part) == 2 and part.isalpha()) or (len(part) == 3 and part.isdigit()):
            out.append(part.upper())  # region, e.g. CN
        else:
            out.append(part)
    return '-'.join(out)


def normalize_code(value):
    """
    Canonical spelling of a language code or name.

    'AR' -> 'ar', 'zh_cn' -> 'zh-CN', 'Arabic' -> 'ar', 'Tunisian Derja' -> 'aeb', 'aeb-latn' -> 'aeb-Latn';
    'auto' stays 'auto' (valid for the *source* language only).
    """
    if not isinstance(value, string_types) or not value.strip():
        raise ValueError('Language must be a non-empty string.')
    raw = value.strip()
    low = raw.lower().replace('_', '-')
    if low == 'auto':
        return 'auto'
    if low in _NAME_TO_CODE:
        return _NAME_TO_CODE[low]
    if low in _LOWER_CODES:
        return _LOWER_CODES[low]
    module = _llm()
    if module is not None:
        identity = module.language_id(raw)  # e.g. 'Tunisian Derja' -> 'aeb'
        if identity in module._DIALECT_INFO:
            return identity
    if not _CODE_RE.match(raw):
        raise ValueError("Unknown language %r. Use an ISO code such as 'fr', 'zh-CN' or 'ar'." % (value,))
    return _canonical(low)


def language_name(code):
    """
    English name of a language code (falls back to the code itself).
    """
    if code in LANGUAGES:
        return LANGUAGES[code]
    module = _llm()
    if module is not None and code in module._DIALECT_INFO:
        return module._DIALECT_INFO[code][1]
    base = code.split('-')[0]
    if base in LANGUAGES:
        return '%s (%s)' % (LANGUAGES[base], code[len(base) + 1:]) if '-' in code else LANGUAGES[base]
    return code


def _region_tags(code):
    """
    ar-XX style tags engines such as MyMemory use for an Arabic dialect code (aeb -> ar-TN).
    """
    module = _llm()
    if module is None:
        return []
    for row in module._ARABIC_DIALECTS:
        if code == row[0] or code in row[3]:
            return [tag for tag in (row[0],) + tuple(row[3]) if tag != code and tag.startswith('ar-')]
    return []


def resolve_language(code, supported):
    """
    Map ``code`` onto a value found in ``supported`` (a list of codes, or a {name: code} mapping).

    Engines are picky: Google accepts 'zh-CN' but rejects 'zh'; MyMemory wants 'ar-SA' rather than 'ar'.
    Returns None when nothing fits (dialects are never silently downgraded to plain Arabic).
    """
    if isinstance(supported, dict):
        codes = []
        for value in supported.values():
            if value not in codes:
                codes.append(value)
        names = dict((str(k).lower(), v) for k, v in supported.items())
    else:
        codes, names = list(supported), {}
    if code == 'auto':
        return 'auto'
    lowered = dict((c.lower(), c) for c in codes)
    candidates = [code] + _region_tags(code) + list(_LEGACY.get(code, ()))
    for cand in candidates:
        if cand.lower() in lowered:
            return lowered[cand.lower()]
    for cand in candidates:
        if cand.lower() in names:
            return names[cand.lower()]
    is_dialect = code in dialect_codes() or bool(_region_tags(code))
    base = code.split('-')[0]
    if not is_dialect and '-' not in code:
        # Prefer the engine's entry for the plain language name ('french' -> 'fr-FR'), then 'xx-XX',
        # then the first regional variant.
        named = names.get(LANGUAGES.get(base, '').lower())
        if named and named.split('-')[0].lower() == base.lower():
            return named
        doubled = '%s-%s' % (base, base.upper())
        if doubled.lower() in lowered:
            return lowered[doubled.lower()]
        for preferred in _PREFERRED.get(base, ()):
            if preferred.lower() in lowered:
                return lowered[preferred.lower()]
        for supported_code in codes:
            if supported_code.split('-')[0].lower() == base.lower():
                return supported_code
    if not is_dialect and '-' in code and base.lower() in lowered:  # 'pt-BR' on an engine that only knows 'pt'
        return lowered[base.lower()]
    return None
