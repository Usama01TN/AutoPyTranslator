# coding=utf-8
"""
Setup
"""
from setuptools import setup, find_packages
from os.path import join, dirname, abspath
from runpy import run_path
from re import search
import io

HERE = dirname(abspath(__file__))
REPOSITORY = 'https://github.com/UsamaTN/AutoPyTranslator'
with io.open(join(HERE, 'autopytranslator', 'version.py'), encoding='utf-8') as handle:
    # (exec() would fail on Python 2: "encoding declaration in Unicode string")
    about = {'__version__': search(r"__version__\s*=\s*['\"]([^'\"]+)['\"]", handle.read()).group(1)}
try:
    with io.open(join(HERE, 'README.md'), encoding='utf-8') as handle:
        long_description = handle.read()
except IOError:
    long_description = ''
# One extra per translation provider; the same table tells users what to install when a provider is missing.
# (extras.py has no imports, so it can be read here before any dependency exists.)
extras_require = run_path(join(HERE, 'autopytranslator', 'extras.py'))['build_extras']()

setup(
    name='autopytranslator',
    version=about['__version__'],
    url=REPOSITORY,
    project_urls={
        'Source': REPOSITORY,
        'Changelog': REPOSITORY + '/blob/main/CHANGELOG.md',
        'Issues': REPOSITORY + '/issues',
    },
    author='Usama Aininou',
    author_email='ininou.oussematn@gmail.com',
    description='Autopytranslator is intelligent python library and commandline to translate py projects '
                'automatically, with the translation provider of your choice.',
    long_description=long_description,
    long_description_content_type='text/markdown',
    license='MIT',
    python_requires='>=2.7, !=3.0.*, !=3.1.*, !=3.2.*, !=3.3.*',
    packages=find_packages(exclude=['tests', 'tests.*']),
    package_data={'autopytranslator': ['providers/docs/*.md']},
    # Only what every provider shares (the HTTP gateways and several engines use requests).
    # Everything else is chosen with an extra, e.g. pip install "autopytranslator[ctranslate2]".
    install_requires=['requests'],
    extras_require=extras_require,
    entry_points={'console_scripts': ['autopytranslator=autopytranslator.__main__:main']},
    keywords=['translator', 'translate', 'tool', 'i18n', 'localization'],
    classifiers=[
        'Development Status :: 5 - Production/Stable',
        'Intended Audience :: Developers',
        'Natural Language :: English',
        'Operating System :: OS Independent',
        'Programming Language :: Python',
        'Programming Language :: Python :: 2',
        'Programming Language :: Python :: 2.7',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.5',
        'Programming Language :: Python :: 3.6',
        'Programming Language :: Python :: 3.7',
        'Programming Language :: Python :: 3.8',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Programming Language :: Python :: 3.13',
        'Programming Language :: Python :: 3.14',
        'Topic :: Software Development :: Internationalization',
        'Topic :: Software Development :: Libraries :: Python Modules',
    ]
)
