# coding=utf-8
"""
Local CTranslate2 translation plugin.
"""
from os.path import realpath, isabs, isdir, isfile, join, dirname
from sentencepiece import SentencePieceProcessor
from ctranslate2 import Translator
from os import walk

try:
    from os import fspath
except ImportError:  # Python < 3.6
    def fspath(pth):
        return pth if hasattr(pth, 'encode') else str(pth)

try:
    FileNotFoundError
except NameError:  # Python 2
    FileNotFoundError = IOError
from sys import path

if dirname(__file__) not in path:
    path.append(dirname(__file__))
if dirname(dirname(__file__)) not in path:
    path.append(dirname(dirname(__file__)))

try:
    from ..translatorplugin import TranslatorPlugin
except:
    from translatorplugin import TranslatorPlugin


class CTranslate2Plugin(TranslatorPlugin):
    """
    Use converted encoder-decoder models with local SentencePiece files.
    For other tokenizers supply encode/decode callables returning/accepting
    lists of token strings. Language tags are model-specific; configure
    sourcePrefix and targetPrefix explicitly when required.
    """

    def __init__(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        """
        super(CTranslate2Plugin, self).__init__(*args, **kwargs)
        self._translator = None
        self._loaded = None
        self._tokenizers = {}

    def refreshModels(self, modelDir='.'):
        """
        Discover converted models under the configured directory.
        """
        self.models = sorted(realpath(directory) for directory, _, files in walk(
            modelDir) if 'model.bin' in files and 'config.json' in files)
        return self.models

    def _modelPath(self, modelDir):
        if not self.model:
            raise ValueError(u'Select a converted CTranslate2 model first.')
        pth = fspath(self.model)
        if not isabs(pth) and not isdir(pth):
            pth = join(modelDir, pth)
        pth = realpath(pth)
        if not isfile(join(pth, u'model.bin')):
            raise FileNotFoundError(u'Missing model.bin in {}'.format(pth))
        return pth

    def _load(self, pth, args, kwargs):
        key = (pth, args, kwargs)
        if key != self._loaded:
            translator = Translator(pth, *args, **kwargs)
            self._translator = translator
            self._loaded = key
            self._tokenizers.clear()
        return self._translator

    def _tokenizer(self, pth, explicit, side):
        if explicit:
            file = fspath(explicit)
            if not isabs(file) and not isfile(file):
                file = join(pth, file)
        else:
            names = (['source.spm', u'source.model'] if side == 'source' else
                     ['target.spm', u'target.model']) + ['sentencepiece.model', u'shared.spm', u'spiece.model']
            file = next((join(pth, n) for n in names if isfile(join(pth, n))), None)
        if file is None or not isfile(file):
            raise FileNotFoundError(u'Missing {} tokenizer; supply a tokenizer path or callable.'.format(side))
        file = realpath(file)
        if file not in self._tokenizers:
            self._tokenizers[file] = SentencePieceProcessor(model_file=str(file))
        return self._tokenizers[file]

    def translate(self, *args, **kwargs):
        """
        Translate text; optional positional order: text, source, target.
        Backend constructor options belong in translatorArgs/translatorKwargs.
        Common constructor options can also be passed directly.
        Remaining keyword arguments are passed to translate_batch.
        Returns an empty string on error and sets lastError.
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
            if not hasattr(self.text, 'encode'):
                raise TypeError(u'text must be a string')
            if not self.text.strip() or (self.languageSource and self.languageSource == self.languageTarget):
                return self.text
            pth = self._modelPath(kwargs.pop(u'modelDir', u''))
            translatorArgs = tuple(kwargs.pop(u'translatorArgs', ()))
            translatorKwargs = dict(kwargs.pop(u'translatorKwargs', {}))
            for name in (u'device', u'device_index', u'compute_type', u'inter_threads',
                         'intra_threads', u'max_queued_batches', u'flash_attention', 'tensor_parallel', u'files'):
                if name in kwargs:
                    translatorKwargs[name] = kwargs.pop(name)
            if 'computeType' in kwargs:
                translatorKwargs['compute_type'] = kwargs.pop(u'computeType')
            sourceTokenizer = kwargs.pop(u'sourceTokenizer', None)
            targetTokenizer = kwargs.pop(u'targetTokenizer', None)
            encode = kwargs.pop(u'encode', None) or (
                lambda text: self._tokenizer(pth, sourceTokenizer, u'source').encode(text, out_type=str))
            decode = kwargs.pop(u'decode', None) or (
                lambda tkn: self._tokenizer(pth, targetTokenizer, u'target').decode(tkn))
            translator = self._load(pth, translatorArgs, translatorKwargs)

            def tags(value, lang):
                if callable(value):
                    value = value(lang)
                return [value] if hasattr(value, 'encode') else list(value)

            prefix = tags(kwargs.pop(u'sourcePrefix', []), self.languageSource)
            suffix = tags(kwargs.pop(u'sourceSuffix', []), self.languageSource)
            target = tags(kwargs.pop(u'targetPrefix', []), self.languageTarget)
            if target:
                kwargs['target_prefix'] = [target]
            if kwargs.get(u'asynchronous'):
                raise ValueError(u'The plugin requires synchronous translation.')
            result = translator.translate_batch([prefix + list(encode(self.text)) + suffix], **kwargs)
            tokens = result[0].hypotheses[0]
            if target and tokens[:len(target)] == target:
                tokens = tokens[len(target):]
            return decode(tokens)
        except Exception as exc:
            self.lastError = str(exc)
            return ''
