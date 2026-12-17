# coding=utf-8
"""
Command line interface: ``autopytranslator <command>`` (or ``python -m autopytranslator <command>``).
Commands:
--------
translate:   translate a Python file or project.
scan:        list the strings that would be translated (no network access).
providers:   list providers, or show one provider in detail.
models:      list the models of a provider.
languages:   list the languages a provider/model supports.
text:        translate one piece of text (quick way to test a provider).
"""
from __future__ import print_function, unicode_literals
from logging import INFO, DEBUG, WARNING, basicConfig, getLogger
from os import environ, dup2, devnull, O_WRONLY, open as os_open
import sys
from sys import exit, argv
from argparse import ArgumentParser, SUPPRESS
from getpass import getpass
from json import dumps

try:
    from .registry import DEFAULT_MODEL, DEFAULT_PROVIDER, Provider, ProviderError, describe_providers, \
        get_plugin_class, provider_id
    from .config import ProviderChoice, build_providers, load_config, parse_option_pairs, resolve_choice
    from .extractor import DEFAULT_FUNCTIONS, SourceError, decode_source, extract_strings
    from .compat import PY2, argv_text, echo, filesystem_encoding, read_line, to_text
    from .project import MODES, ProjectTranslator, RunOptions, iter_python_files
    from .languages import all_codes, language_name, normalize_code
    from .engine import TranslationEngine
    from .extras import install_hint
    from .version import __version__
except:
    from registry import DEFAULT_MODEL, DEFAULT_PROVIDER, Provider, ProviderError, describe_providers, \
        get_plugin_class, provider_id
    from config import ProviderChoice, build_providers, load_config, parse_option_pairs, resolve_choice
    from extractor import DEFAULT_FUNCTIONS, SourceError, decode_source, extract_strings
    from compat import PY2, argv_text, echo, filesystem_encoding, read_line, to_text
    from project import MODES, ProjectTranslator, RunOptions, iter_python_files
    from languages import all_codes, language_name, normalize_code
    from engine import TranslationEngine
    from extras import install_hint
    from version import __version__

COMMANDS = ('translate', 'scan', 'providers', 'models', 'languages', 'text')
log = getLogger('autopytranslator')


def _err(text):
    echo(text, sys.stderr)


# --------------------------------------------------------------------------- #
# argument parsers
# --------------------------------------------------------------------------- #
def _provider_parent():
    parent = ArgumentParser(add_help=False)
    group = parent.add_argument_group('provider selection')
    group.add_argument('-p', '--provider', help='Translation provider (default: %s). '
                                                'See `autopytranslator providers`.' % DEFAULT_PROVIDER)
    group.add_argument('-m', '--model', help='Model of the provider (default for %s: %s). '
                                             'See `autopytranslator models`.' % (DEFAULT_PROVIDER, DEFAULT_MODEL))
    group.add_argument('-o', '--option', action='append', metavar='KEY=VALUE',
                       help='Provider option, repeatable (e.g. -o temperature=0.1). See `providers NAME`.')
    group.add_argument('--api-key', '--apikey', dest='api_key',
                       help="API key (prefer the provider's environment variable).")
    group.add_argument('--platform', help=SUPPRESS)  # 1.x: --platform GoogleTranslator
    group.add_argument('--proxy', help='HTTP(S) proxy URL.')
    group.add_argument('--timeout', type=float, help='Network timeout in seconds (LLM providers).')
    group.add_argument('--fallback', action='append', metavar='PROVIDER[:MODEL]',
                       help='Provider to try when the primary one fails, repeatable.')
    group.add_argument('-i', '--interactive', action='store_true',
                       help='Choose provider, model and options from a menu.')
    group.add_argument('--config', help='Config file (default: ./autopytranslator.json).')
    group.add_argument('--plugin', action='append', metavar='MODULE',
                       help='Python module with extra TranslatorPlugin classes to import, repeatable.')
    verbosity = parent.add_mutually_exclusive_group()
    verbosity.add_argument('-v', '--verbose', action='store_true', help='Show debug information.')
    verbosity.add_argument('-q', '--quiet', action='store_true', help='Only show warnings and errors.')
    return parent


def _scan_parent():
    parent = ArgumentParser(add_help=False)
    group = parent.add_argument_group('which strings')
    group.add_argument('--scope', choices=('calls', 'all'), default=None,
                       help='calls: only strings passed to translation functions (default); '
                            'all: every string that looks like text.')
    group.add_argument('--function', action='append', dest='functions', metavar='NAME',
                       help='Translation function name, repeatable (default: %s).' % ', '.join(DEFAULT_FUNCTIONS))
    group.add_argument('--docstrings', action='store_true', help='With --scope all, include docstrings.')
    group.add_argument('--translate-all', action='store_true', help=SUPPRESS)  # 1.x: --scope all
    group.add_argument('--exclude', action='append', metavar='GLOB', help='Skip matching files, repeatable.')
    return parent


def build_parser():
    """
    :return: ArgumentParser
    """
    prov, scan = _provider_parent(), _scan_parent()
    parser = ArgumentParser(
        prog='autopytranslator',
        description='Translate Python apps and projects automatically with the provider of your choice.',
        epilog='Run `autopytranslator COMMAND --help` for details.')
    parser.add_argument('-V', '--version', action='version', version='autopytranslator %s' % __version__)
    sub = parser.add_subparsers(dest='command', metavar='COMMAND')
    t = sub.add_parser('translate', parents=[prov, scan], help='Translate a Python file or project.')
    t.add_argument('target', help='Python file or directory.')
    t.add_argument('-t', '--to', '--to-languages', dest='to', metavar='LANGS',
                   help="Target language(s), comma separated (e.g. ar,fr,zh-CN) or 'all'.")
    t.add_argument('-f', '--from', '--from-language', dest='source', metavar='LANG',
                   help='Source language (default: auto).')
    t.add_argument('--mode', '--output-mode', dest='mode', choices=MODES, default=None,
                   help='json: write language catalogs (default); clone: write translated copies; '
                        'inplace: rewrite the files.')
    t.add_argument('--output-path', help='Where to write catalogs/clones (default: next to the target).')
    t.add_argument('--retranslate', action='store_true', help='Also redo translations that already exist.')
    t.add_argument('--dry-run', action='store_true', help='Show what would happen; contact no provider.')
    t.add_argument('--no-backup', action='store_true', help='inplace mode: do not write .bak files.')
    t.add_argument('-y', '--yes', action='store_true', help='Do not ask for confirmation (inplace mode).')
    t.add_argument('--workers', type=int, default=None, help='Parallel requests (default: 1).')
    t.add_argument('--no-protect', action='store_true',
                   help='Do not shield {placeholders} and %%s while translating.')
    s = sub.add_parser('scan', parents=[scan], help='List the strings that would be translated.')
    s.add_argument('target', help='Python file or directory.')
    s.add_argument('--json', action='store_true', help='Machine readable output.')
    s.add_argument('--config', help=SUPPRESS)
    p = sub.add_parser('providers', parents=[prov], help='List providers, or show one provider in detail.')
    p.add_argument('name', nargs='?', help='Show details of this provider.')
    m = sub.add_parser('models', parents=[prov], help='List the models of a provider.')
    m.add_argument('--filter', help='Only show models containing this text.')
    sub.add_parser('languages', parents=[prov], help='List the languages of a provider/model.')
    x = sub.add_parser('text', parents=[prov], help='Translate one piece of text.')
    x.add_argument('text', help="Text to translate ('-' reads standard input).")
    x.add_argument('-t', '--to', metavar='LANG', help='Target language.')
    x.add_argument('-f', '--from', dest='source', metavar='LANG', help='Source language (default: auto).')
    return parser


# --------------------------------------------------------------------------- #
# provider choice
# --------------------------------------------------------------------------- #
def _choice_from_args(args, config):
    options = parse_option_pairs(args.option)
    for key, value in (('api_key', args.api_key), ('proxy', args.proxy), ('timeout', args.timeout)):
        if value is not None:
            options[key] = value
    provider, model = args.provider, args.model
    if getattr(args, 'platform', None) and not provider:  # AutoPyTranslator 1.x flag
        provider, model = 'deep_translator', model or args.platform
    choice = resolve_choice(provider, model, options, config)
    if args.interactive:
        choice = _interactive_choice(choice)
    return choice


def _ask(prompt):
    try:
        return to_text(read_line(prompt.encode(filesystem_encoding(), 'replace') if PY2 else prompt),
                       filesystem_encoding()).strip()
    except EOFError:
        return ''


def _pick(answer, items, default):
    if not answer:
        return default
    if answer.isdigit() and 1 <= int(answer) <= len(items):
        return items[int(answer) - 1]
    return answer


def _interactive_choice(current):
    """
    Menu to choose provider, model and options (Enter keeps the shown default).
    """
    rows = describe_providers()
    names = [row['id'] for row in rows if row['available']]
    echo('\nProviders:')
    for index, row in enumerate(rows, 1):
        mark = '  (default)' if row['id'] == current.provider else ''
        note = '' if row['available'] else '  [not installed: %s]' % row['reason'][:60]
        echo('  %2d. %-16s %s%s%s' % (index, row['id'], row['title'][:44], mark, note))
    ids = [row['id'] for row in rows]
    provider = _pick(_ask('Provider [%s]: ' % current.provider), ids, current.provider) or current.provider
    cls = get_plugin_class(provider)
    pid = provider_id(cls)
    options = dict(current.options) if pid == current.provider else {}
    model = current.model if pid == current.provider else None

    models = []
    try:
        models = Provider(pid, model, options).list_models()
    except ProviderError as exc:
        echo('  (could not list models: %s)' % exc)
    default_model = model or Provider(pid, None, options).model
    if models:
        echo('\nModels (%d%s):' % (len(models), ', first 40 shown' if len(models) > 40 else ''))
        for index, name in enumerate(models[:40], 1):
            echo('  %2d. %s%s' % (index, name, '  (default)' if name == default_model else ''))
    model = _pick(_ask('Model [%s] (number or name): ' % (default_model or 'required')), models[:40],
                  default_model)

    echo('\nOptions (blank line to finish), e.g. temperature=0.1  max_tokens=500  extra_prompt=Formal tone')
    if getattr(cls, '_ENV_KEYS', None) and 'api_key' not in options and not any(environ.get(k) for k in cls._ENV_KEYS):
        key = to_text(getpass('API key for %s (hidden, not saved): ' % pid), filesystem_encoding()).strip()
        if key:
            options['api_key'] = key
    while True:
        pair = _ask('Option KEY=VALUE: ')
        if not pair:
            break
        try:
            options.update(parse_option_pairs([pair]))
        except ProviderError as exc:
            echo('  %s' % exc)
    return ProviderChoice(pid, model, options)


def _setup(args):
    from .providers.translatorplugin import TranslatorPlugin  # noqa: F401 - makes plugin loading explicit
    for module in getattr(args, 'plugin', None) or []:
        __import__(module)
    config = load_config(getattr(args, 'config', None))
    return config, list(getattr(args, 'fallback', None) or config.get('fallbacks') or [])


def _languages_arg(value, config):
    raw = value if value is not None else config.get('targets', config.get('to'))
    if raw is None:
        raise ProviderError('Choose target language(s) with --to, e.g. --to ar,fr.', 'config')
    items = raw if isinstance(raw, list) else to_text(raw).replace(';', ',').split(',')
    return [to_text(i).strip() for i in items if to_text(i).strip()]


# --------------------------------------------------------------------------- #
# commands
# --------------------------------------------------------------------------- #
_OPTION_HELP = {
    'llm': ['temperature, max_tokens, ...  any chat-completion API field, forwarded as-is',
            'timeout                       request timeout in seconds',
            'extra_prompt                  your own instructions or glossary for the model',
            'base_url                      only for self-hosted gateways that allow it (omniroute, ollama)',
            'api_key / proxy               prefer the environment variable / --proxy'],
    'mt': ['region, use_free_api, custom_url, ...  engine specific constructor options (checked by the engine)',
           'api_key / proxy                        for engines that need a key; or the environment'],
}


def cmd_providers(args):
    _setup(args)
    rows = describe_providers()
    if args.name:
        cls = get_plugin_class(args.name)
        pid = provider_id(cls)
        row = [r for r in rows if r['id'] == pid][0]
        echo('%s - %s' % (pid, row['title']))
        echo('  default model: %s' % (row['model'] or '(none - choose one with --model)'))
        if row['base_url']:
            echo('  endpoint:      %s' % row['base_url'])
        if row['env']:
            echo('  API key env:   %s' % ', '.join(row['env']))
        echo('  models:        autopytranslator models -p %s' % pid)
        echo('  options (use with -o KEY=VALUE):')
        for line in _OPTION_HELP['llm' if row['base_url'] else 'mt']:
            echo('    ' + line)
        return 0
    width = max([14] + [len(row['model']) for row in rows])  # model ids such as vendor/model-name are long
    line = '%%-18s %%-6s %%-%ds %%-24s %%s' % width
    echo(line % ('PROVIDER', 'TYPE', 'DEFAULT MODEL', 'API KEY ENV', 'STATUS'))
    for row in rows:
        star = ' *' if row['id'] == DEFAULT_PROVIDER else ''
        kind = 'llm' if row['base_url'] else 'mt'
        status = 'ready' if row['available'] else 'missing: %s' % row['reason'][:40]
        echo(line % (row['id'] + star, kind, row['model'] or '-', (row['env'][0] if row['env'] else '-'), status))
    echo('\n* default: provider %s, model %s.  Details: autopytranslator providers NAME' %
         (DEFAULT_PROVIDER, DEFAULT_MODEL))
    missing = [row['id'] for row in rows if not row['available'] and install_hint(row['id'])]
    if missing:
        first = DEFAULT_PROVIDER if DEFAULT_PROVIDER in missing else missing[0]
        echo('Install a missing provider with its extra, e.g. %s (or "autopytranslator[all]" for every provider).' %
             install_hint(first))
    return 0


def _provider_from(args):
    config, fallbacks = _setup(args)
    choice = _choice_from_args(args, config)
    return config, fallbacks, choice


def cmd_models(args):
    config, _fallbacks, choice = _provider_from(args)
    provider = build_providers(choice, (), config)[0]
    needle = (args.filter or '').lower()
    for name in provider.list_models():
        if needle in name.lower():
            echo(name + ('   (default)' if name == provider.model else ''))
    return 0


def cmd_languages(args):
    config, _fallbacks, choice = _provider_from(args)
    provider = build_providers(choice, (), config)[0]
    codes = provider.list_languages()
    if not codes:
        echo('%s accepts any language; common codes:' % provider.label())
        codes = all_codes()
    for code in codes:
        echo('%-12s %s' % (code, language_name(code)))
    return 0


def cmd_text(args):
    config, fallbacks, choice = _provider_from(args)
    target = args.to or _languages_arg(None, config)[0]
    text = to_text(sys.stdin.read(), filesystem_encoding()) if args.text == '-' else args.text
    engine = TranslationEngine(
        build_providers(choice, fallbacks, config), args.source or config.get('source') or 'auto')
    try:
        echo(engine.translate_one(text, target))
    finally:
        engine.close()
    return 0


def cmd_scan(args):
    config = load_config(getattr(args, 'config', None))
    scope = args.scope or ('all' if args.translate_all else None) or config.get('scope') or 'calls'
    functions = args.functions or config.get('functions') or DEFAULT_FUNCTIONS
    rows, problems = [], []
    for path in iter_python_files(args.target, args.exclude or config.get('exclude') or ()):
        try:
            with open(path, 'rb') as handle:
                text, _enc = decode_source(handle.read())
            for ref in extract_strings(text, scope=scope, functions=functions, include_docstrings=args.docstrings):
                rows.append({'file': to_text(path, filesystem_encoding()), 'line': ref.lineno, 'kind': ref.kind,
                             'text': ref.text})
        except (SourceError, IOError, OSError) as exc:
            problems.append({'file': to_text(path, filesystem_encoding()), 'error': to_text(exc)})
    if args.json:
        echo(to_text(dumps({'strings': rows, 'problems': problems}, ensure_ascii=False, indent=2)))
    else:
        for row in rows:
            echo("%s:%d: %s" % (row['file'], row['line'], dumps(row['text'], ensure_ascii=False)))
        for problem in problems:
            _err('skipped %s: %s' % (problem['file'], problem['error']))
        echo('\n%d string(s), %d unique, in %d file(s).' % (
            len(rows), len(set(r['text'] for r in rows)), len(set(r['file'] for r in rows))))
    return 0 if not problems else 1


def cmd_translate(args):
    config, fallbacks, choice = _provider_from(args)
    source = normalize_code(args.source or config.get('source') or 'auto')
    mode = args.mode or config.get('mode') or 'json'
    providers = build_providers(choice, fallbacks, config)
    engine = TranslationEngine(providers, source, workers=args.workers or int(config.get('workers', 1)),
                               protect_placeholders=not args.no_protect)
    try:
        wanted = _languages_arg(args.to, config)
        if wanted == ['all']:
            codes = providers[0].list_languages()
            if not codes:
                raise ProviderError('%s cannot list languages; name them with --to.' % choice.label(), 'config')
            wanted = [c for c in codes if normalize_code(c) != source]
        options = RunOptions(
            targets=wanted, source=source, mode=mode, output_dir=args.output_path,
            scope=args.scope or ('all' if args.translate_all else None) or config.get('scope') or 'calls',
            functions=args.functions or config.get('functions') or DEFAULT_FUNCTIONS,
            include_docstrings=args.docstrings, retranslate=args.retranslate, dry_run=args.dry_run,
            backup=not args.no_backup, exclude=args.exclude or config.get('exclude') or ())
        if mode == 'inplace' and not args.dry_run and not args.yes:
            if not sys.stdin.isatty():
                raise ProviderError('inplace mode rewrites your files; add --yes to confirm.', 'config')
            answer = _ask('Rewrite %s in place (%s .bak backups)? [y/N] ' % (
                args.target, 'with' if options.backup else 'WITHOUT'))
            if answer.lower() not in ('y', 'yes'):
                echo('Cancelled.')
                return 1
        _err('Provider: %s   source: %s   targets: %s   mode: %s' % (
            providers[0].label(), source, ', '.join(wanted), mode))
        report = ProjectTranslator(engine, options).run(args.target)
    finally:
        engine.close()

    echo('\nFiles scanned: %d   unique strings: %d   translated: %d   already translated: %d' % (
        report.files_scanned, report.strings_found, report.strings_translated, report.strings_cached))
    for path in report.files_written:
        echo('  wrote %s' % to_text(path, filesystem_encoding()))
    for note in report.notes:
        echo('  note: %s' % note)
    for path, reason in report.skipped_files:
        _err('  skipped %s: %s' % (to_text(path, filesystem_encoding()), reason))
    if report.failures:
        _err('\n%d translation(s) failed:' % len(report.failures))
        for lang, text, error in report.failures[:10]:
            _err('  [%s] %s: %s' % (lang, dumps(text[:50], ensure_ascii=False), error))
        if len(report.failures) > 10:
            _err('  ... and %d more' % (len(report.failures) - 10))
    return 0 if report.ok else 1


# --------------------------------------------------------------------------- #
def main(args=None):
    args = argv_text(argv[1:] if args is None else args)
    # AutoPyTranslator 1.x style: `autopytranslator myfile.py --to-languages fr` means `translate`.
    if args and args[0] not in COMMANDS and not args[0].startswith('-'):
        args.insert(0, 'translate')
    parser = build_parser()
    if not args:
        parser.print_help()
        return 0
    args = parser.parse_args(args)
    if not getattr(args, 'command', None):
        parser.print_help()
        return 0
    level = DEBUG if getattr(args, 'verbose', False) else WARNING if getattr(args, 'quiet', False) else INFO
    basicConfig(level=level, format='%(message)s', stream=sys.stderr)
    if args.command == 'text' and args.to is None and not _has_config_target(args):
        parser.error('text: choose the target language with --to')
    handlers = {'translate': cmd_translate, 'scan': cmd_scan, 'providers': cmd_providers,
                'models': cmd_models, 'languages': cmd_languages, 'text': cmd_text}
    try:
        return handlers[args.command](args)
    except (ProviderError, ValueError, IOError, OSError) as exc:
        if getattr(exc, 'errno', None) == 32:  # EPIPE: `autopytranslator providers | head`
            try:  # keep the interpreter from complaining again while it flushes stdout at exit
                dup2(os_open(devnull, O_WRONLY), sys.stdout.fileno())
            except Exception:  # noqa: BLE001
                pass
            return 0
        _err('error: %s' % to_text(exc))
        return 2
    except KeyboardInterrupt:
        _err('\nInterrupted.')
        return 130


def _has_config_target(args):
    try:
        return bool(load_config(getattr(args, 'config', None)).get('targets'))
    except ProviderError:
        return False


if __name__ == '__main__':  # pragma: no cover
    exit(main())
