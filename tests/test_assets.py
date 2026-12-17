# -*- coding: utf-8 -*-
"""
Test assets.
"""
from __future__ import unicode_literals
from xml.etree.ElementTree import fromstring
from os.path import join, dirname, abspath
from struct import unpack
from pytest import mark
from re import search

ASSETS = join(dirname(dirname(abspath(__file__))), 'assets')
SVGS = ('icon.svg', 'icon-transparent.svg', 'banner.svg', 'social-preview.svg')


def read(name):
    with open(join(ASSETS, name), 'rb') as handle:
        return handle.read()


@mark.parametrize('name', SVGS)
def test_svgs_are_well_formed_self_contained_and_outlined(name):
    root = fromstring(read(name))
    tags = set(element.tag.split('}')[-1] for element in root.iter())
    assert root.tag.endswith('svg') and root.get('viewBox')
    assert not tags & set(['text', 'tspan', 'image', 'script', 'foreignObject'])  # No font or network dependence.
    assert not search(br'href=|@import|url\((?!#)', read(name))


def test_icon_ico_contains_the_standard_sizes():
    data = read('icon.ico')
    count = unpack('<H', data[4:6])[0]
    sizes = sorted((bytearray(data[6 + 16 * i:7 + 16 * i])[0] or 256) for i in range(count))
    assert sizes == [16, 24, 32, 48, 64, 128, 256]


def test_png_exports_have_the_documented_dimensions():
    def size(name):
        data = read(name)
        assert data[:8] == b'\x89PNG\r\n\x1a\n'
        return unpack('>II', data[16:24])

    assert size('banner.png') == (1600, 500) and size('banner@2x.png') == (3200, 1000)
    assert size('social-preview.png') == (1280, 640)  # GitHub's recommended size.
    assert len(read('social-preview.png')) < 1024 * 1024  # GitHub's upload limit.
    for px in (16, 32, 64, 256, 512, 1024):
        assert size('icon-%d.png' % px) == (px, px)


def test_readme_shows_the_banner():
    root = dirname(ASSETS)
    with open(join(root, 'README.md'), 'rb') as handle:
        assert b'assets/banner.svg' in handle.read()
