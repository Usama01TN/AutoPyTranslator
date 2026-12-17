# coding=utf-8
"""
Local Argos Translate plugin.
"""
from argostranslate.package import get_installed_packages, install_from_path
from argostranslate.translate import get_installed_languages
from os.path import isfile, splitext, dirname
from sys import path

try:
    from os import fspath
except ImportError:  # Python < 3.6
    def fspath(pth):
        return pth if hasattr(pth, 'encode') else str(pth)

if dirname(__file__) not in path:
    path.append(dirname(__file__))
if dirname(dirname(__file__)) not in path:
    path.append(dirname(dirname(__file__)))

try:
    from ..translatorplugin import TranslatorPlugin
except:
    from translatorplugin import TranslatorPlugin


class ArgosTranslatePlugin(TranslatorPlugin):
    """
    Use installed Argos packages, including supported pivot translations.
    """

    def __init__(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        """
        super(ArgosTranslatePlugin, self).__init__(*args, **kwargs)
        if not self.model:
            self.model = 'argos'
        if not self.models:
            self.models = ['argos']

    def refreshModels(self):
        """
        Expose the Argos engine as a model and its installed language codes.
        """
        self.models = ['argos']
        self.setLanguages(u'argos', sorted(lang.code for lang in get_installed_languages()))
        return self.models

    @staticmethod
    def getLanguagePairs():
        """
        Return directly installed source/target pairs (not pivot routes).
        """
        return sorted({(p.from_code, p.to_code) for p in get_installed_packages()
                       if getattr(p, u'type', u'translate') == 'translate' and p.from_code and p.to_code})

    def installModel(self, pth):
        """
        Install an existing local .argosmodel archive; never auto-download.
        :param pth: str | unicode
        :return: bool
        """
        self.lastError = ''
        try:
            pth = fspath(pth)
            if not isfile(pth) or splitext(pth)[1].lower() != '.argosmodel':
                raise ValueError(u'Provide an existing .argosmodel file.')
            install_from_path(pth)
            self.refreshModels()
            return True
        except Exception as exc:
            self.lastError = str(exc)
            return False

    def translate(self, *args, **kwargs):
        """
        Optional positional order: text, source, target. Use ISO language codes.
        :param args: any
        :param kwargs: any
        :return: str | unicode
        """
        self.lastError = ''
        try:
            if len(args) > 3:
                raise TypeError(u'Expected at most text, source, target.')
            for i, name in enumerate((u'text', u'languageSource', u'languageTarget')):
                if name in kwargs:
                    setattr(self, name, kwargs.pop(name))
                elif i < len(args):
                    setattr(self, name, args[i])
            if 'model' in kwargs:
                self.model = kwargs.pop(u'model')
            if kwargs:
                raise TypeError(u'Unsupported options: {}'.format(u', '.join(kwargs)))
            if self.model != 'argos':
                raise ValueError(u'Argos uses model="argos"; select packages through language codes.')
            if not hasattr(self.text, 'encode'):
                raise TypeError(u'text must be a string')
            if not self.text.strip():
                return self.text
            if not self.languageSource or not self.languageTarget:
                raise ValueError(u'Specify both source and target language codes.')
            if self.languageSource == self.languageTarget:
                return self.text
            languages = {lang.code: lang for lang in get_installed_languages()}
            source = languages.get(self.languageSource)
            target = languages.get(self.languageTarget)
            if source is None or target is None:
                raise ValueError(u'Source or target language is not installed.')
            engine = source.get_translation(target)
            if engine is None:
                raise ValueError(u'No installed translation route for {} -> {}'.format(source.code, target.code))
            return engine.translate(self.text)
        except Exception as exc:
            self.lastError = str(exc)
            return ''
