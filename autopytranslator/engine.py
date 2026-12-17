# coding=utf-8
"""
Translation engine: turns a list of strings into translations using one or more providers.
It sits between the application code and the providers and adds what every provider needs:
* a fallback chain (primary, fallback1, ...): strings a provider fails on are retried with the next one;
* placeholder safety (see placeholders.py) for every provider;
* line splitting and whitespace preservation for classic machine translation engines;
* de-duplication and optional parallel requests.
"""
from __future__ import unicode_literals
from re import compile, DOTALL, UNICODE
from threading import Lock, Thread
from logging import getLogger

try:
    from queue import Queue, Empty
except ImportError:  # Python 2
    from Queue import Queue, Empty

try:
    from .placeholders import PlaceholderError, protect, restore, same_placeholders
    from .registry import Provider, ProviderError
    from .languages import normalize_code
    from .compat import to_text
except:
    from placeholders import PlaceholderError, protect, restore, same_placeholders
    from registry import Provider, ProviderError
    from languages import normalize_code
    from compat import to_text

__all__ = ['TranslationEngine', 'Result']
log = getLogger('autopytranslator')
_EDGES = compile(r'^(\s*)(.*?)(\s*)$', DOTALL | UNICODE)
_FATAL = ('auth', 'config')


class Result(object):
    """
    Outcome for one source string.
    """

    def __init__(self, source, text, ok, error=None, provider=''):
        self.source, self.text, self.ok, self.error, self.provider = source, text, ok, error, provider

    def __repr__(self):
        return 'Result(ok=%r, text=%r, error=%r)' % (self.ok, self.text, self.error)


class _Plan(object):
    """
    How one string is sent to one provider and put back together.
    """

    def __init__(self, prefix, suffix, lines, joiner):
        self.prefix, self.suffix, self.lines, self.joiner = prefix, suffix, lines, joiner


class TranslationEngine(object):
    """
    :param providers: a Provider or a list of them (primary first, then fallbacks)
    :param source: source language code, or 'auto'
    :param workers: parallel requests (default 1)
    :param protect_placeholders: shield {name} / %s from classic engines
    :param on_progress: optional callback(done, total)
    """

    def __init__(self, providers, source='auto', workers=1, protect_placeholders=True, on_progress=None):
        self.providers = [providers] if isinstance(providers, Provider) else list(providers)
        if not self.providers:
            raise ValueError(u'At least one provider is required.')
        self.source = normalize_code(source)
        self.workers = max(1, int(workers))
        self.protect = protect_placeholders
        self.on_progress = on_progress

    @property
    def provider(self):
        return self.providers[0]

    def close(self):
        for provider in self.providers:
            provider.close()

    def translate_one(self, text, target):
        """
        Translate a single string or raise ProviderError.
        """
        result = self.translate_many([text], target)[text]
        if not result.ok:
            raise ProviderError(result.error or 'translation failed')
        return result.text

    def translate_many(self, texts, target):
        """
        {text: Result} for every distinct string in texts.
        """
        target = normalize_code(target)
        if target == 'auto':
            raise ValueError("The target language cannot be 'auto'.")
        unique, seen = [], set()
        for text in texts:
            if text not in seen:
                seen.add(text)
                unique.append(text)
        results, pending = {}, []
        for text in unique:
            if not text.strip() or self.source == target:
                results[text] = Result(text, text, True)
            else:
                pending.append(text)
        errors = {}
        for provider in self.providers:
            if not pending:
                break
            done, failed = self._run(provider, pending, target)
            results.update(done)
            errors.update(failed)
            pending = [t for t in pending if t in failed]
            if pending and provider is not self.providers[-1]:
                log.warning(u'%s failed for %d string(s); trying the next provider.', provider.name, len(pending))
        for text in pending:
            results[text] = Result(text, text, False, errors.get(text, 'translation failed'))
        return results

    # ------------------------------------------------------------------ #
    def _plan(self, provider, text):
        match = _EDGES.match(text)
        prefix, core, suffix = match.groups()
        if provider.kind == 'llm':  # chat models handle newlines and placeholders themselves
            return _Plan(prefix, suffix, [('', core, '', [])], '')
        lines = []
        for line in core.split('\n'):
            lead, body, trail = _EDGES.match(line).groups()
            if not body:
                lines.append((lead, '', trail, []))
                continue
            items = []
            if self.protect:
                body, items = protect(body)
            lines.append((lead, body, trail, items))
        return _Plan(prefix, suffix, lines, '\n')

    def _run(self, provider, texts, target):
        plans = dict((t, self._plan(provider, t)) for t in texts)
        units, seen = [], set()
        for plan in plans.values():
            for _lead, unit, _trail, _items in plan.lines:
                if unit and unit not in seen:
                    seen.add(unit)
                    units.append(unit)
        translated, fatal = self._translate_units(provider, units, target)
        done, failed = {}, {}
        for text, plan in plans.items():
            try:
                out_lines = []
                for lead, unit, trail, items in plan.lines:
                    if not unit:
                        out_lines.append(lead + trail)
                        continue
                    value = translated[unit]
                    if isinstance(value, ProviderError):
                        raise value
                    out_lines.append(lead + restore(value, items) + trail)
                final = plan.prefix + plan.joiner.join(out_lines) + plan.suffix
                if not same_placeholders(text, final):
                    raise PlaceholderError('placeholders changed during translation')
                done[text] = Result(text, final, True, provider='%s:%s' % (provider.name, provider.model))
            except (ProviderError, PlaceholderError) as exc:
                failed[text] = fatal or to_text(exc)
        return done, failed

    def _translate_units(self, provider, units, target):
        """
        Translate unique units; returns ({unit: text | ProviderError}, fatal message or '').
        """
        out, fatal, lock = {}, [], Lock()
        counter = [0]

        def work(unit):
            if fatal:
                out[unit] = ProviderError(fatal[0], 'config')
                return
            try:
                out[unit] = provider.translate(unit, self.source, target)
            except ProviderError as exc:
                out[unit] = exc
                if exc.kind in _FATAL:
                    with lock:
                        fatal.append(to_text(exc))
            if self.on_progress:
                with lock:
                    counter[0] += 1
                    self.on_progress(counter[0], len(units))

        if self.workers > 1 and len(units) > 1:
            queue = Queue()
            for unit in units:
                queue.put(unit)

            def runner():
                """
                :return: None
                """
                while True:
                    try:
                        unit = queue.get_nowait()
                    except Empty:
                        return
                    work(unit)

            threads = [Thread(target=runner) for _ in range(min(self.workers, len(units)))]
            for thread in threads:
                thread.daemon = True
                thread.start()
            for thread in threads:
                thread.join()
        else:
            for unit in units:
                work(unit)
        return out, (fatal[0] if fatal else '')
