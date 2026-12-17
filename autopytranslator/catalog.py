# coding=utf-8
"""
Translation catalogs: one flat JSON file per language.
``languages/fr.json``::
    {
      "Welcome to my program": "Bienvenue dans mon program",
      "Save": ""
    }
Keys are the exact source strings, values the translations. An empty value means "not translated yet" and is
filled by the next run, so catalogs can be reviewed and corrected by hand: existing non-empty translations are
never overwritten unless --retranslate is requested. Files are written atomically.
"""
from __future__ import unicode_literals
from os.path import isdir, splitext, join, basename, exists
from collections import OrderedDict
from threading import RLock
from json import loads
from os import listdir

try:
    from .compat import (string_types, read_text_file, json_dumps, to_text, write_bytes_atomic)
    from .languages import normalize_code
except:
    from compat import (string_types, read_text_file, json_dumps, to_text, write_bytes_atomic)
    from languages import normalize_code

__all__ = ['Catalog', 'CatalogError', 'catalog_file', 'list_catalogs', 'RESERVED_FILES']
#: files in a catalog directory that are not language catalogs
RESERVED_FILES = ('default', 'settings')


class CatalogError(Exception):
    """
    A catalog file is unreadable or invalid.
    """


def catalog_file(directory, language):
    return join(directory, normalize_code(language) + '.json')


def list_catalogs(directory):
    """
    {language code: file} for every catalog found in directory.
    """
    found = {}
    if isdir(directory):
        for name in sorted(listdir(directory)):
            stem, ext = splitext(name)
            if ext == '.json' and stem not in RESERVED_FILES:
                found[to_text(stem)] = join(directory, name)
    return found


class Catalog(object):
    """
    In-memory view of one catalog file.
    """

    def __init__(self, path, language=''):
        self.path = path
        self.language = language or splitext(basename(path))[0]
        self.data = {}
        self._order = []
        self._dirty = False
        self._lock = RLock()

    @classmethod
    def open(cls, directory, language):
        language = normalize_code(language)
        catalog = cls(catalog_file(directory, language), language)
        catalog.load()
        return catalog

    def load(self):
        with self._lock:
            self.data, self._order = {}, []
            if exists(self.path):
                try:
                    raw = loads(read_text_file(self.path), object_pairs_hook=_pairs)
                except (OSError, IOError, ValueError) as exc:
                    raise CatalogError('Cannot read %s: %s' % (self.path, exc))
                if not isinstance(raw, list) or not all(isinstance(p, tuple) and len(p) == 2 for p in raw):
                    raise CatalogError('%s must contain a JSON object of source -> translation.' % self.path)
                for key, value in raw:
                    if isinstance(key, string_types) and isinstance(value, string_types):
                        if key not in self.data:
                            self._order.append(key)
                        self.data[key] = value
            self._dirty = False
        return self

    def save(self):
        """
        Write the file if anything changed; returns whether a write happened.
        """
        with self._lock:
            if not self._dirty:
                return False
            ordered = _ordered(self._order, self.data)
            write_bytes_atomic(self.path, (json_dumps(ordered) + '\n').encode('utf-8'))
            self._dirty = False
            return True

    def get(self, text):
        """
        Translation of text, or None when missing or still empty.
        """
        with self._lock:
            value = self.data.get(text)
            if value is None:  # catalogs made by 1.x used lower-cased, stripped keys
                value = self.data.get(text.lower().strip())
            return value or None

    def set(self, text, value):
        with self._lock:
            if text not in self.data:
                self._order.append(text)
            if self.data.get(text) != value:
                self.data[text] = value
                self._dirty = True

    def add_missing(self, texts):
        """
        Add untranslated (empty) entries for unknown strings; returns how many.
        """
        added = 0
        with self._lock:
            for text in texts:
                if text not in self.data:
                    self.data[text] = ''
                    self._order.append(text)
                    added += 1
            if added:
                self._dirty = True
        return added

    def pending(self, texts, retranslate=False):
        """
        Texts that still need a translation.
        """
        with self._lock:
            seen, out = set(), []
            for text in texts:
                if text not in seen:
                    seen.add(text)
                    if retranslate or not self.get(text):
                        out.append(text)
            return out

    def __len__(self):
        return len(self.data)

    def __contains__(self, text):
        return text in self.data


def _pairs(pairs):
    return list(pairs)


def _ordered(order, data):
    """
    Keep the file order stable (dict order is arbitrary on Python 2 and before 3.7).
    """
    result = OrderedDict()
    for key in order:
        result[key] = data[key]
    return result
