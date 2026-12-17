# coding=utf-8
"""
Optional local dialect classifier adapter, NOT a translation plugin.
"""
from transformers import AutoConfig, AutoModelForSequenceClassification, AutoTokenizer, pipeline
from os.path import isdir
from math import isfinite
from re import search

try:
    from os import fspath
except ImportError:  # Python < 3.6
    def fspath(pth):
        return pth if hasattr(pth, 'encode') else str(pth)


class TunBERTDialectHelper(object):
    """
    Requires an already fine-tuned, converted HF sequence-classification checkpoint.
    """

    def __init__(self):
        self.lastError = ''
        self._classifier = None
        self._labels = {}

    def loadModel(self, model_dir, label_map=None, device=-1):
        self.lastError = ''
        try:
            if not isinstance(label_map, dict) or not label_map or any(
                    not hasattr(k, 'encode') or not hasattr(v, 'encode') for k, v in label_map.items()):
                raise ValueError(u'Supply an explicit model label -> project language code map.')
            model_dir = fspath(model_dir)
            if not isdir(model_dir):
                raise ValueError(u'Provide a local fine-tuned Hugging Face classifier directory.')
            config = AutoConfig.from_pretrained(model_dir, local_files_only=True, trust_remote_code=False)
            if not any(name.endswith(u'ForSequenceClassification') for name in (config.architectures or [])):
                raise ValueError(u'Expected a trained sequence-classification checkpoint, not base TunBERT.')
            if set(config.id2label.values()) != set(label_map):
                raise ValueError(u'label_map must cover every checkpoint label exactly.')
            model, info = AutoModelForSequenceClassification.from_pretrained(
                model_dir, local_files_only=True, trust_remote_code=False,
                output_loading_info=True, use_safetensors=True)
            if any(info.get(key) for key in (u'missing_keys', u'mismatched_keys', u'error_msgs')):
                raise ValueError(u'Checkpoint is incomplete or incompatible; refusing a randomly initialized head.')
            tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True, trust_remote_code=False)
            classifier = pipeline(u'text-classification', model=model, tokenizer=tokenizer, device=device)
            self._classifier, self._labels = classifier, dict(label_map)
            return True
        except Exception as exc:
            self.lastError = str(exc) if isinstance(
                exc, ValueError) else type(exc).__name__ + ': classifier loading failed.'
            return False

    def predict(self, text, min_confidence=0.8):
        """
        Return model label, mapped language and score; abstain below threshold.
        """
        self.lastError = ''
        try:
            if self._classifier is None:
                raise ValueError(u'Load a fine-tuned local classifier using loadModel() first.')
            if not hasattr(text, 'encode') or not text.strip():
                raise ValueError(u'Provide nonempty Arabic-script text.')
            if not search(r'[\u0621-\u064a\u066e-\u06d3]', text):
                raise ValueError(u'TunBERT was trained on Arabic script; transliterate Arabizi first.')
            if isinstance(min_confidence, bool) or not isinstance(
                    min_confidence, (int, float)) or not 0 <= min_confidence <= 1:
                raise ValueError(u'min_confidence must be between 0 and 1.')
            result = self._classifier(text, truncation=True, max_length=128)[0]
            label, score = result['label'], float(result['score'])
            if label not in self._labels or not isfinite(score) or not 0 <= score <= 1:
                raise ValueError(u'Unexpected classifier result.')
            return {'label': label, u'language': self._labels[label] if score >= min_confidence else '',
                    u'score': score}
        except Exception as exc:
            self.lastError = str(exc) if isinstance(exc, ValueError) else type(
                exc).__name__ + ': classification failed.'
            return {}

    def detect(self, text, **kwargs):
        return self.predict(text, **kwargs).get(u'language', u'')
