# -*- coding: utf-8 -*-
"""
Test project.
"""
from __future__ import unicode_literals
from autopytranslator.project import ProjectTranslator, RunOptions
from autopytranslator.engine import TranslationEngine
from autopytranslator.extractor import compiles
from autopytranslator.registry import Provider
from os.path import dirname, isdir, join, basename, exists
from os import chmod, stat, listdir, makedirs
from tests.conftest import FakePlugin
from pytest import raises, fixture, mark
from sys import platform
from json import loads, dumps
import io

APP = 'from lib import tr\nprint(tr("Hello world"))\nprint(tr("Save file"))\nx = "not translated"\n'


def write(path, text, encoding='utf-8'):
    folder = dirname(path)
    if folder and not isdir(folder):
        makedirs(folder)
    with io.open(path, 'wb') as handle:
        handle.write(text.encode(encoding))


def read(path):
    with io.open(path, 'rb') as handle:
        return handle.read().decode('utf-8')


@fixture
def proj(tmpdir):
    root = str(tmpdir)
    write(join(root, 'app.py'), APP)
    write(join(root, 'pkg', 'mod.py'), 'def f():\n    return tr("Hello world")\n')
    write(join(root, 'venv', 'skip.py'), 'tr("Should be ignored")\n')
    write(join(root, 'broken.py'), 'def (:\n')
    return root


def run(path, **kw):
    kw.setdefault('targets', ['fr'])
    engine = TranslationEngine([Provider('fake')], 'en')
    return ProjectTranslator(engine, RunOptions(source='en', **kw)).run(path)


def test_default_json_mode_never_modifies_sources(proj):
    before = dict((p, read(p)) for p in [join(proj, 'app.py'), join(proj, 'pkg', 'mod.py')])
    report = run(proj)
    assert dict((p, read(p)) for p in before) == before  # the 1.x default mode overwrote these
    data = loads(read(join(proj, 'languages', 'fr.json')))
    assert data == {'Hello world': '[fr] Hello world', 'Save file': '[fr] Save file'}  # deduplicated, venv skipped
    assert report.strings_found == 2 and report.strings_translated == 2
    assert [basename(p) for p, _why in report.skipped_files] == ['broken.py']
    assert not report.ok  # a file that cannot be read is reported, not hidden.


def test_rerun_only_translates_missing_and_keeps_manual_edits(proj):
    run(proj)
    catalog = join(proj, 'languages', 'fr.json')
    data = loads(read(catalog))
    data['Hello world'], data['Save file'] = 'Bonjour le monde', ''
    write(catalog, dumps(data))
    del FakePlugin.calls[:]
    report = run(proj)
    assert [c[0] for c in FakePlugin.calls] == ['Save file']
    assert loads(read(catalog))['Hello world'] == 'Bonjour le monde' and report.strings_cached == 1
    run(proj, retranslate=True)
    assert loads(read(catalog))['Hello world'] == '[fr] Hello world'


def test_multiple_languages_make_multiple_catalogs(proj):
    run(proj, targets=['fr', 'ar', 'zh-CN'])
    assert sorted(listdir(join(proj, 'languages'))) == ['ar.json', 'fr.json', 'zh-CN.json']


def test_clone_mode_writes_per_language_copies_and_keeps_originals(proj):
    run(proj, mode='clone', targets=['fr'])
    clone = join(proj, 'translations', 'fr')
    assert 'tr("[fr] Hello world")' in read(join(clone, 'app.py'))
    assert exists(join(clone, 'pkg', 'mod.py'))
    assert read(join(proj, 'app.py')) == APP


def test_inplace_rewrites_with_backup_for_one_language_only(proj):
    with raises(ValueError):
        run(proj, mode='inplace', targets=['fr', 'de'])
    run(proj, mode='inplace', targets=['fr'])
    new = read(join(proj, 'app.py'))
    assert 'tr("[fr] Hello world")' in new and 'x = "not translated"' in new and compiles(new.encode('utf-8'))
    assert read(join(proj, 'app.py.bak')) == APP


def test_inplace_without_backup_and_dry_run(proj):
    run(proj, mode='inplace', dry_run=True)
    assert read(join(proj, 'app.py')) == APP and not FakePlugin.calls
    run(proj, mode='inplace', backup=False)
    assert not exists(join(proj, 'app.py.bak'))


@mark.skipif(platform.startswith('win'), reason='Windows has no POSIX permission bits: chmod only toggles read-only')
def test_inplace_keeps_file_permissions(proj):
    path = join(proj, 'app.py')
    chmod(path, 0o755)
    run(proj, mode='inplace')
    assert stat(path).st_mode & 0o777 == 0o755


def test_failed_strings_stay_untouched_in_rewritten_files(proj):
    FakePlugin.fail_texts = set(['Save file'])
    report = run(proj, mode='clone')
    out = read(join(proj, 'translations', 'fr', 'app.py'))
    assert 'tr("[fr] Hello world")' in out and 'tr("Save file")' in out
    assert [(lang, text) for lang, text, _e in report.failures] == [('fr', 'Save file')]


def test_single_file_target_and_output_path(tmpdir):
    path = join(str(tmpdir), 'one.py')
    write(path, 'tr("Only one")\n')
    out = join(str(tmpdir), 'out')
    run(path, output_dir=out)
    assert exists(join(out, 'languages', 'fr.json'))


def test_latin1_file_roundtrips_in_its_own_encoding(tmpdir):
    path = join(str(tmpdir), 'old.py')
    write(path, "# -*- coding: latin-1 -*-\nx = tr('caf\xe9 noir')\n", 'latin-1')
    run(path, mode='inplace', backup=False)
    with open(path, 'rb') as handle:
        assert b'[fr] caf\xe9 noir' in handle.read()


def test_non_ascii_translation_gets_a_coding_cookie_for_python_2(tmpdir):
    class Arabic(FakePlugin):
        def translate(self, *args, **kwargs):
            self.lastError = ''
            return 'مرحبا'

    from autopytranslator import providers
    providers.AVAILABLE_PLUGINS['ArabicPlugin'] = Arabic
    try:
        path = join(str(tmpdir), 'a.py')
        write(path, 'print(tr("Hello"))\n')
        engine = TranslationEngine([Provider('arabic')], 'en')
        ProjectTranslator(engine, RunOptions(['ar'], source='en', mode='inplace', backup=False)).run(path)
    finally:
        del providers.AVAILABLE_PLUGINS['ArabicPlugin']
    text = read(path)
    assert text.startswith('# coding=utf-8\n') and 'مرحبا' in text and compiles(text.encode('utf-8'))
