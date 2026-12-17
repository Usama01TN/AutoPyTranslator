# coding=utf-8
"""
Install "deep_translator" for every Python version.
* Python 3.7+      : plain ``pip install deep-translator``.
* Python 2 / < 3.7 : current deep-translator needs Python 3.7+ (pip would pick a very old release on 3.6), so
                     release 1.9.0 is downloaded and converted to old Python syntax (annotations, f-strings,
                     ``super()``, ``typing`` ...), then installed.
Run it through ``python install.py`` or directly: ``python deeptranslator_setup.py``.
This script itself runs on Python 2 and 3.
"""
from __future__ import print_function
from os.path import dirname, abspath, join, realpath, exists
from sys import executable, version_info, exit, version
from re import findall, sub, escape, compile
from subprocess import check_call
from tempfile import mkdtemp
from os import walk, listdir
from hashlib import sha256
from shutil import rmtree
from json import loads
from os import sep
import tarfile
import io

VERSION = '1.9.0'
HERE = dirname(abspath(__file__))
PACKAGE_DIR = join(HERE, 'package')


def removePrefix(text, prefix):
    if text.startswith(prefix):
        return text[len(prefix):]
    return text


def removeSuffix(text, suffix):
    if suffix and text.endswith(suffix):
        return text[:-len(suffix)]
    return text


_FSTRING = compile(r"""(?<![\w'"])f(?:"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)')""")
_FIELD = compile(r'\{\{|\}\}|\{([^{}!:]+)(![rsa])?(:[^{}]*)?\}')


def _convertFString(match):
    """
    f"text {value!r} {number:.2f}" -> "text {!r} {:.2f}".format(value, number)
    """
    quote = '"' if match.group(1) is not None else "'"
    body = match.group(1) if match.group(1) is not None else match.group(2)
    arguments = []

    def field(found):
        if found.group(0) in ('{{', '}}'):
            return found.group(0)
        arguments.append(found.group(1).strip())
        return '{' + (found.group(2) or '') + (found.group(3) or '') + '}'

    template = _FIELD.sub(field, body)
    if not arguments:
        template = template.replace('{{', '{').replace('}}', '}')
        return quote + template + quote
    return quote + template + quote + '.format(' + ', '.join(arguments) + ')'


def convertSource(source):
    """
    Convert Python 3 only syntax of deep_translator's source code to syntax that Python 2 understands.
    """
    source = sub(r'(\)\s*->)', '):  #', source)  # return annotations become comments
    source = source.replace('ept ConnectionError:', 'ept requests.ConnectionError:')
    if not source.startswith('# coding=utf-8'):
        source = '# coding=utf-8\n' + source
    source = sub(r'(\nfrom typing import(.*)\n)', '', source)
    source = sub(r'(\*\*url_params,)', '**url_params', sub(r'(\*\*kwargs,)', '**kwargs', source))
    # Python 2 has no f-strings: join literals that continue on the next line, then use str.format.
    # Only real f"..." literals are converted (plain templates such as "/{version}/translate" are untouched).
    source = sub(r'"([\r\n]+[ \t]*)(f?")', ' ', source)
    source = _FSTRING.sub(_convertFString, source)
    # str checks must accept Python 2 unicode text
    source = sub(r'isinstance\((\w+), str\)', r'isinstance(\1, (str, type(u"")))', source)
    # parameter annotations
    source = sub(r':\s*dict|:\s*Optional\[\w*]|:\s*str|:\s*int|:\s*List\[\w*]|:\s*bool|'
                 r':\s*Union\[str, List\[str]]', '', source)
    # zero-argument super()
    for match in findall(r'(class [\w_]+\([\w_]*\)[\w\r\n\t\s' + escape(r'_*()[\]=+/-: !.}{#,"@;') +
                         r']*super\(\).__init__)', source):
        found = findall(r'class ([\w_]+)\(([\w_]*)\)[\w\r\n\t\s' + escape(r'_*()[\]=+/-: !.}{#,"@;') +
                        r']*(super\(\).__init__)', match)[0]
        source = source.replace(match, match.replace(found[2], 'super(' + found[0] + ', self).__init__'))
    source = source.replace('\nfrom abc import ABC, abstractmethod',
                            '\nfrom sys import version_info'
                            '\nif version_info >= (3, 4):'
                            '\n\tfrom abc import ABC, abstractmethod'
                            '\nelse:'
                            '\n\tfrom abc import ABCMeta, abstractmethod'
                            '\n\n\tABC = ABCMeta(str("ABC"), (), {})')
    return source


def patch_deepTranslate(pkgPath):
    """
    Convert every .py file below pkgPath in place.
    """
    for root, _dirs, files in walk(pkgPath):
        for name in files:
            if name.endswith('.py'):
                fullPath = join(root, name)
                with io.open(fullPath, 'r', encoding='utf-8') as handle:
                    source = handle.read()
                with io.open(fullPath, 'w', encoding='utf-8', newline='\n') as handle:
                    handle.write(convertSource(source))


def pipInstall(*arguments):
    check_call([executable, '-m', 'pip', 'install'] + list(arguments))


def download(directory):
    """
    Download the deep-translator sdist from PyPI and verify the SHA-256 digest PyPI publishes for it.
    Returns the path of the .tar.gz file.
    """
    try:
        from urllib.request import urlopen
    except ImportError:  # Python 2
        from urllib2 import urlopen
    print(u'Status: Downloading deep-translator %s ...' % VERSION)
    meta = loads(urlopen('https://pypi.org/pypi/deep-translator/%s/json' % VERSION, timeout=60).read().decode('utf-8'))
    for item in meta['urls']:
        if item.get('packagetype') == 'sdist':
            data = urlopen(item['url'], timeout=120).read()
            if sha256(data).hexdigest() != item['digests']['sha256']:
                raise RuntimeError('The downloaded deep-translator file does not match its published SHA-256.')
            target = join(directory, item['filename'])
            with open(target, 'wb') as handle:
                handle.write(data)
            return target
    raise RuntimeError('deep-translator %s has no source distribution on PyPI.' % VERSION)


def extract(tarball, directory):
    """
    Extract the sdist and return the folder that contains its setup.py (rejects unsafe member paths).
    """
    with tarfile.open(tarball) as archive:
        base = realpath(directory)
        for member in archive.getmembers():
            if not realpath(join(directory, member.name)).startswith(base + sep):
                raise RuntimeError('Unsafe path in archive: %s' % member.name)
        archive.extractall(directory)
    for name in listdir(directory):
        if exists(join(directory, name, 'setup.py')):
            return join(directory, name)
    raise RuntimeError('setup.py not found in the downloaded package.')


def main(arg=None):
    if version_info >= (3, 7):
        print(u'Status: installing deep-translator from PyPI...')
        pipInstall('deep-translator')
        return 0
    print(u'Status: Python %s needs a converted deep-translator %s.' % (version.split()[0], VERSION))
    work = mkdtemp(prefix='deeptranslate-')
    try:
        tarball = download(work)
        source = extract(tarball, join(work, 'src'))
        patch_deepTranslate(join(source, 'deep_translator'))
        pipInstall('requests', 'beautifulsoup4==4.9.3' if version_info < (3,) else 'beautifulsoup4')
        pipInstall('--ignore-requires-python', '--no-deps', source)
    finally:
        rmtree(work, ignore_errors=True)
    print(u'Status: deep_translator is installed.')
    return 0


if __name__ == '__main__':
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--last-updates', action='store_true', help='kept for compatibility; ignored.')
    exit(main(parser.parse_args()))
