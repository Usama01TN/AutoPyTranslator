# coding=utf-8
"""
Python 2.7 / 3.x compatibility helpers.
The core of AutoPyTranslator is written in the common subset of both languages. This module hides the
remaining differences (text types, input, file replacement, console output, ...).
"""
from __future__ import print_function, unicode_literals
import sys
from sys import version_info, getfilesystemencoding
from os.path import exists, isdir, abspath, dirname
from os import remove, rename, umask, chmod, makedirs as _os_makedirs
from json import dumps, loads
from tempfile import mkstemp
from shutil import copymode
from errno import EEXIST
import io

PY2 = version_info[0] == 2

if PY2:
    text_type = unicode  # noqa: F821
    binary_type = str
    string_types = (basestring,)  # noqa: F821
    read_line = raw_input  # noqa: F821
else:
    text_type = str
    binary_type = bytes
    string_types = (str,)
    read_line = input


def to_text(value, encoding='utf-8'):
    """
    Return value as text (unicode on Python 2, str on Python 3).
    """
    if isinstance(value, binary_type):
        return value.decode(encoding, 'replace')
    if isinstance(value, text_type):
        return value
    return text_type(value)


def to_native(value, encoding='utf-8'):
    """
    Return value as the native str type (bytes on Python 2, text on Python 3), for APIs that need it.
    """
    if PY2:
        return value.encode(encoding) if isinstance(value, text_type) else value
    return value.decode(encoding) if isinstance(value, binary_type) else value


def filesystem_encoding():
    return getfilesystemencoding() or 'utf-8'


def argv_text(args):
    """
    Decode command line arguments (bytes on Python 2).
    """
    return [to_text(a, filesystem_encoding()) for a in args]


def echo(text='', stream=None, end='\n'):
    """
    Print text without ever failing on an unencodable character (old consoles, pipes on Python 2).
    """
    stream = stream or sys.stdout  # looked up at call time so redirected / captured streams work
    text = to_text(text) + end
    if PY2:
        encoding = getattr(stream, 'encoding', None) or 'utf-8'
        stream.write(text.encode(encoding, 'replace'))
    else:
        try:
            stream.write(text)
        except UnicodeEncodeError:
            encoding = getattr(stream, 'encoding', None) or 'utf-8'
            stream.write(text.encode(encoding, 'replace').decode(encoding))
    try:
        stream.flush()
    except Exception:
        pass


def makedirs(path):
    """
    os.makedirs(path, exist_ok=True) for every Python version.
    """
    try:
        _os_makedirs(path)
    except OSError as exc:
        if exc.errno != EEXIST or not isdir(path):
            raise

try:
    from os import replace, fdopen
except:
    def replace(source, destination):
        """
        Atomically replace destination with source (os.replace is Python 3.3+; Windows needs a fallback on Python 2).
        """
        try:
            rename(source, destination)
        except OSError:
            if exists(destination):
                remove(destination)
            rename(source, destination)


def write_bytes_atomic(path, data):
    """
    Write data to path through a temporary file in the same directory.
    """
    directory = dirname(abspath(path))
    makedirs(directory)
    handle, temp = mkstemp(dir=directory, prefix='.tmp-', suffix='.part')
    try:
        with fdopen(handle, 'wb') as fh:
            fh.write(data)
        if exists(path):
            copymode(path, temp)  # keep the permissions of a file that is being rewritten
        else:
            osUmask = umask(0)
            umask(osUmask)
            chmod(temp, 0o666 & ~osUmask)  # mkstemp would make new files private (0600)
        replace(temp, path)
    except BaseException:
        try:
            remove(temp)
        except OSError:
            pass
        raise


def read_text_file(path, encoding='utf-8-sig'):
    with io.open(path, 'r', encoding=encoding) as fh:
        return fh.read()


def json_dumps(value):
    """
    Pretty JSON as text with real (not escaped) non-ASCII characters on both Python versions.
    """
    return to_text(dumps(value, ensure_ascii=False, indent=2, sort_keys=False, separators=(',', ': ')))


def json_loads_file(path):
    return loads(read_text_file(path))


def is_ascii(text):
    try:
        text.encode('ascii')
        return True
    except UnicodeError:
        return False
