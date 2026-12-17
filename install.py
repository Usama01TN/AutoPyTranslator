# coding=utf-8
"""
Install AutoPyTranslator and everything it needs, on any Python version.
    python install.py                 # install
    python install.py --build         # install, then build a standalone executable
deep_translator is installed by deeptranslator_setup.py (from PyPI on Python 3.6+, converted automatically on
Python 2 and older Python 3 versions). Everything else is installed by pip.
"""
from __future__ import print_function
from os.path import join, dirname, abspath
from subprocess import check_call
from sys import executable

HERE = dirname(abspath(__file__))


def main():
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)  # type: ArgumentParser
    parser.add_argument('--build', action='store_true', help='Build the code as a standalone app.')
    parser.add_argument('--last-updates', action='store_true', help='kept for compatibility; ignored.')
    parser.add_argument('--no-deep-translator', action='store_true',
                        help='Do not install deep_translator (use another provider only).')
    args = parser.parse_args()
    if not args.no_deep_translator:
        check_call([executable, join(HERE, 'deeptranslator_setup.py')], cwd=HERE)
    check_call([executable, '-m', 'pip', 'install', '.'], cwd=HERE)
    if args.build:
        check_call([executable, join(HERE, 'build_exe.py')], cwd=HERE)


if __name__ == '__main__':
    main()
