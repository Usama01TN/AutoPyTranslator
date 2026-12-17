# coding=utf-8
"""
Build a standalone ``autopytranslator`` executable with PyInstaller:  python build_exe.py
The providers are discovered at run time, so all submodules are collected explicitly.
"""
from __future__ import print_function
from os.path import join, isfile, isdir, dirname, abspath
from sys import maxsize, executable, path, exit
from subprocess import call, check_call
from tempfile import mkdtemp
from platform import system

HERE = dirname(abspath(__file__))
ENTRY = ('# coding=utf-8\nfrom sys import exit\nfrom autopytranslator.__main__ import main\n\n'
         'if __name__ == "__main__":\n    exit(main())\n')


def main():
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        check_call([executable, '-m', 'pip', 'install', 'PyInstaller'])

    path.insert(0, HERE)
    try:
        from autopytranslator.version import __version__
    except:
        from .autopytranslator.version import __version__

    architecture = 'x64' if maxsize > 2 ** 32 else 'x86'
    platform = system().lower()
    for prefix, name in (('win', 'win'), ('andr', 'android'), ('lin', 'linux'), ('darwin', 'darwin')):
        if platform.startswith(prefix):
            platform = name
            break
    else:
        raise RuntimeError(u'Unknown platform')
    buildDir = join(HERE, __version__, platform, architecture)
    entryDir = mkdtemp()
    entry = join(entryDir, 'autopytranslator_entry.py')
    with open(entry, 'w') as handle:
        handle.write(ENTRY)
    command = [executable, '-m', 'PyInstaller', '--name', 'autopytranslator', '--onefile', '--clean',
               '--noconfirm', '--paths', HERE, '--collect-submodules', 'autopytranslator',
               '--specpath', buildDir, '--distpath', buildDir, '--workpath', join(buildDir, 'build')]
    icon = join(HERE, 'assets', 'icon.ico')
    if platform == 'win' and isfile(icon):
        command += ['--icon', icon]
    upx = join(HERE, 'upx', platform, architecture)
    if isdir(upx):
        command += ['--upx-dir', upx]
    return call(command + [entry])


if __name__ == '__main__':
    exit(main())
