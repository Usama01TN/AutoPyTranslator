# coding=utf-8
"""
Translate a whole Python file or project.
Output modes
------------
json    (default) never touches your sources; writes ``<out>/languages/<lang>.json`` catalogs which
        AutoTranslate reads at runtime.
clone   writes translated copies of the sources to ``<out>/translations/<lang>/...``.
inplace rewrites the files themselves (one target language; ``.bak`` backups by default).
"""
from __future__ import unicode_literals
from os.path import join, relpath, realpath, isfile, isdir, dirname, exists
from logging import getLogger
from fnmatch import fnmatch
from os import sep, walk
from shutil import copy2

try:
    from .extractor import DEFAULT_FUNCTIONS, SourceError, compiles, decode_source, ensure_coding_cookie, \
        extract_strings, rewrite_source
    from .compat import makedirs, write_bytes_atomic
    from .languages import normalize_code
    from .catalog import Catalog
except:
    from extractor import DEFAULT_FUNCTIONS, SourceError, compiles, decode_source, ensure_coding_cookie, \
        extract_strings, rewrite_source
    from compat import makedirs, write_bytes_atomic
    from languages import normalize_code
    from catalog import Catalog

__all__ = ['RunOptions', 'Report', 'ProjectTranslator', 'iter_python_files', 'MODES']
log = getLogger('autopytranslator')
MODES = ('json', 'clone', 'inplace')
_SKIP_DIRS = frozenset(('.git', '.hg', '.svn', '__pycache__', '.venv', 'venv', '.tox', '.nox', 'node_modules',
                        'build', 'dist', '.mypy_cache', '.pytest_cache', '.ruff_cache', 'site-packages'))


class RunOptions(object):
    """
    RunOptions class.
    """

    def __init__(self, targets, source='auto', mode='json', output_dir=None, scope='calls',
                 functions=DEFAULT_FUNCTIONS, include_docstrings=False, retranslate=False, dry_run=False,
                 backup=True, exclude=()):
        self.targets, self.source, self.mode, self.output_dir = list(targets), source, mode, output_dir
        self.scope, self.functions, self.include_docstrings = scope, functions, include_docstrings
        self.retranslate, self.dry_run, self.backup, self.exclude = retranslate, dry_run, backup, exclude


class Report(object):
    """
    Report class.
    """

    def __init__(self):
        self.files_scanned = 0
        self.strings_found = 0
        self.strings_translated = 0
        self.strings_cached = 0
        self.files_written = []
        self.skipped_files = []  # (path, reason)
        self.failures = []  # (language, text, error)
        self.notes = []

    @property
    def ok(self):
        return not self.failures and not any('error' in reason for _p, reason in self.skipped_files)


def iter_python_files(target, exclude=(), skip=()):
    """
    Python files below target (or target itself), skipping virtualenvs, caches and anything matching exclude.
    """
    if isfile(target):
        return [target]
    skipped = [realpath(p) for p in skip]
    found = []
    for root, dirs, files in walk(target):  # symlinked directories are not followed
        dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS and not d.endswith('.egg-info')
                         and realpath(join(root, d)) not in skipped)
        for name in sorted(files):
            if not name.endswith(('.py', '.pyw')):
                continue
            path = join(root, name)
            rel = relpath(path, target).replace(sep, '/')
            if any(fnmatch(rel, pat) or fnmatch(name, pat) for pat in exclude):
                continue
            found.append(path)
    return found


class ProjectTranslator(object):
    """
    ProjectTranslator class.
    """

    def __init__(self, engine, options):
        if options.mode not in MODES:
            raise ValueError('mode must be one of %s' % ', '.join(MODES))
        if options.mode == 'inplace' and len(options.targets) != 1:
            raise ValueError('inplace mode rewrites your files, so it accepts exactly one target language.')
        self.engine = engine
        self.options = options
        self.targets = [normalize_code(t) for t in options.targets]
        if any(t == 'auto' for t in self.targets):
            raise ValueError("Target languages must be real languages, not 'auto'.")

    def run(self, target):
        opts = self.options
        report = Report()
        if not exists(target):
            raise IOError('%s does not exist' % target)
        root = target if isdir(target) else (dirname(target) or '.')
        out = opts.output_dir or root
        skip = [join(out, 'languages'), join(out, 'translations')]
        sources = {}
        order = []
        for path in iter_python_files(target, opts.exclude, skip):
            report.files_scanned += 1
            try:
                with open(path, 'rb') as handle:
                    raw = handle.read()
                text, encoding = decode_source(raw)
                refs = extract_strings(text, scope=opts.scope, functions=opts.functions,
                                       include_docstrings=opts.include_docstrings)
            except (SourceError, IOError, OSError) as exc:
                report.skipped_files.append((path, 'error: %s' % exc))
                log.warning('Skipping %s: %s', path, exc)
                continue
            sources[path] = (text, encoding, refs, raw)  # every file: `clone` copies the whole project
            order.append(path)
        texts, seen = [], set()
        for path in order:
            for ref in sources[path][2]:
                if ref.text not in seen:
                    seen.add(ref.text)
                    texts.append(ref.text)
        report.strings_found = len(texts)
        if not texts:
            report.notes.append('No translatable strings found (scope=%s). Try `autopytranslator scan`.'
                                % opts.scope)
            return report
        for lang in self.targets:
            if lang == self.engine.source:
                report.notes.append('Skipped %s: same as the source language.' % lang)
                continue
            log.info('Translating %d string(s) into %s with %s ...', len(texts), lang,
                     self.engine.provider.label())
            if opts.mode == 'json':
                self._json(out, lang, texts, report)
            else:
                translations = self._translate(lang, texts, report)
                self._write_sources(root, out, lang, order, sources, translations, report)
        return report

    def _translate(self, lang, wanted, report):
        if self.options.dry_run:
            report.notes.append('[dry run] %d string(s) would be sent for %s.' % (len(wanted), lang))
            return {}
        results = self.engine.translate_many(wanted, lang)
        out = {}
        for text in wanted:
            res = results[text]
            if res.ok:
                out[text] = res.text
                report.strings_translated += 1
            else:
                report.failures.append((lang, text, res.error or 'translation failed'))
        return out

    def _json(self, out, lang, texts, report):
        catalog = Catalog.open(join(out, 'languages'), lang)
        catalog.add_missing(texts)
        pending = catalog.pending(texts, retranslate=self.options.retranslate)
        report.strings_cached += len(texts) - len(pending)
        translations = self._translate(lang, pending, report)
        for text in pending:
            if text in translations:
                catalog.set(text, translations[text])
        if not self.options.dry_run and catalog.save():
            report.files_written.append(catalog.path)

    def _write_sources(self, root, out, lang, order, sources, translations, report):
        if self.options.dry_run:
            return
        for path in order:
            text, encoding, refs, raw = sources[path]
            try:
                new_text = ensure_coding_cookie(rewrite_source(text, refs, translations), encoding)
                if new_text == text and self.options.mode == 'inplace':
                    continue
                data = new_text.encode(encoding)
                if compiles(raw) and not compiles(data):
                    raise SourceError('the rewritten file would not compile; file left unchanged')
            except (SourceError, UnicodeError) as exc:
                report.skipped_files.append((path, 'error: %s: %s' % (lang, exc)))
                log.warning('Not writing %s: %s', path, exc)
                continue
            if self.options.mode == 'inplace':
                if self.options.backup:
                    copy2(path, path + '.bak')
                destination = path
            else:
                destination = join(out, 'translations', lang, relpath(path, root))
                makedirs(dirname(destination))
            write_bytes_atomic(destination, data)
            report.files_written.append(destination)
