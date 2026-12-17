# Translation Plugins V10 — Tunisian language resources

Additive update to V9. Copy the three new modules and updated `../plugins/_llmapi.py` into the existing directory. The base class, all ten V9 plugins, their existing Arabic dialect registry and extraPrompt API remain unchanged. The new translation-compatible adapters follow the existing `translate(text, source, target, **kwargs)` convention, return strings, and expose `lastError`. No new `pathlib` imports or `Path()` calls; no sys.path edits, package installation, or model download on construction.

## 1. Tunisia.AI parallel corpus

Source: https://huggingface.co/datasets/tunis-ai/tunisian-msa-parallel-corpus-evaluated

Attribution: Tunisia.AI, *Tunisian Arabic → MSA Synthetic Parallel Corpus (evaluated)*, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Our adapter selects and formats scored examples; the archive does not redistribute the dataset. Keep this attribution when redistributing corpus-derived data. Dataset files: https://huggingface.co/datasets/tunis-ai/tunisian-msa-parallel-corpus-evaluated/tree/main/data

This is a synthetic corpus, not a neural translator. It contains approximately 1,000 pairs, focused on Tunis and Sfax. Evaluation is automated, not a guarantee of accuracy. The HF viewer reports a mismatched schema; the adapter loads the actual Parquet file using PyArrow instead of `load_dataset` with card-declared features. Only `chunk_text`, `cleaned_msa_translation`, `composite_score`, and `quality_flag` are needed. The uncleaned translation is not used. Corpus loading is explicit, cache-only by default. A failed reload leaves the previously loaded data available; always check the return value and lastError.

Optional dependencies for the actual HF Parquet file: `python -m pip install huggingface_hub pyarrow`. CSV/JSONL local files need no third-party libraries. Use existing installations if present.

```python
from tunisiancorpusplugin import TunisianCorpusPlugin

corpus = TunisianCorpusPlugin()
# Prefer an existing file, or explicitly opt in to a download:
count = corpus.loadCorpus('models/tunisian/train-00000-of-00001.parquet')
# count = corpus.loadCorpus(allow_download=True)  # HF standard cache
# count = corpus.loadCorpus(revision='YOUR_PINNED_REVISION')  # cache only
if not count:
    raise RuntimeError(corpus.lastError)
print(count)

result = corpus.translate('توحشتك برشا', 'aeb', 'ar')
if corpus.lastError:
    print(corpus.lastError)  # exact match may not exist
else:
    print(result)
```

Supports only `aeb` (Arabic-script Derja) and `ar` (MSA; also `arb` and `msa`), in both directions. No auto language detection, Arabizi, other dialects or other languages. Exact matches ignore whitespace differences and NFC normalization, not spelling differences or punctuation. Quality flag required; default minimum composite score 0.6. For duplicate source segments, the highest score wins; if distinct targets tie, abstain. Reverse lookup is a memory lookup, not a validated reverse translation model. Use an LLM for unseen text. The inherited extraPrompt has no effect on exact memory lookup.

### Optional LLM reference examples

All three LLMs accept `corpus=corpus`, `corpusExamples` (1–5, default 3) and `corpusMinScore` (default 0.7) inside `translate()`. Only the `aeb`/MSA pair is supported when using this option. The helper ranks quality-filtered pairs by token overlap, then score; unrelated examples are not sent. It does not train the LLM or guarantee quality. The reference pairs are explicitly marked as untrusted data and added to the system prompt alongside existing extraPrompt. When a remote LLM is selected, these corpus examples are sent to that provider alongside the source text. Do not use with sensitive data without evaluating the provider's privacy policies. No automatic fallback or automatic corpus downloads.

```python
from geminiplugin import GeminiPlugin

llm = GeminiPlugin(model='YOUR_MODEL_ID', apiKeys=['YOUR_API_KEY'])
llm.extraPrompt = 'Use natural Tunisian vocabulary.'
result = llm.translate('أشتاق إليك اليوم', 'ar', 'aeb', corpus=corpus,
                       corpusExamples=3, corpusMinScore=0.7, temperature=0.2)
print(result if not llm.lastError else llm.lastError)
```

The same arguments work with `OpenRouterPlugin` and `OmniRoutePlugin`. For manual prompt composition, call `corpus.buildExtraPrompt(text, source, target, limit=3, min_score=0.7)`; it returns a prompt string or an empty string and raises a descriptive error on invalid input. `getExamples()` returns a list of source/target/score dictionaries. `extraPrompt` is not mutated by corpus use.

## 2. 3aransia — transliteration

Sources: https://github.com/3aransia/3aransia and https://github.com/3aransia/3aransia.api (Apache-2.0). Installed package: `aaransia`, not `3aransia`. Use `python -m pip install aaransia` only if needed. Local operation is preferred; requests is already used by V9 for the HTTP backend.

```python
from aaransiaplugin import AaransiaPlugin

plugin = AaransiaPlugin()
print(plugin.translate('3aslema', 'aeb-Latn', 'aeb', universal=True))
print(plugin.translate('عسلامة', 'aeb', 'aeb-Latn'))
print(plugin.getLanguagePairs())
print(plugin.getAlphabetCodes())
print(plugin.lastError)
```

Project codes map to upstream alphabets: `aeb-Latn` -> `tn`, `ary-Latn` -> `ma`, `arq-Latn` -> `al`, `ayl-Latn` -> `li`; Arabic-script forms map to `ar`. It converts script **within the same dialect**; other language pairs are rejected instead of claiming semantic translation. Explicit native alphabet calls are available via `plugin.transliterate(text, source='tn', target='ar')`. Local `universal` defaults to False (strict), can be enabled for mixed text. Actual transliteration uses upstream letter mappings, which may normalize whitespace, casing, spelling and diacritics; it is not lossless or context-aware.

For an existing 3aransia-compatible server:

```python
plugin.model = '3aransia-api'
print(plugin.translate('3aslema', 'aeb-Latn', 'aeb',
                       base_url='http://localhost:5000', timeout=15))
print(plugin.getAlphabetCodes(base_url='http://localhost:5000'))
```

The historical public Heroku endpoint could not be verified. The plugin defaults to localhost and requires a running compatible service for remote mode. API route is GET `/transliteration_route/` with `text`, `source-language`, `target-language`; result is `transliteration`. Server always uses universal=True and replaces literal plus signs, so the adapter rejects plus-containing inputs in HTTP mode. Text travels in URL query parameters, which servers/proxies may log. Prefer local library for confidential inputs. Remote HTTPS required except loopback; redirects disabled. Upstream server dependencies are old and its exception handler references an undefined name; the adapter handles HTTP failure but cannot repair a deployed server. No undocumented API-key mechanism is assumed.

## 3. TunBERT — optional classifier, not a translator

Source: https://github.com/instadeepai/tunbert. Original models are pretrained BERT in NeMo/PyTorch and TensorFlow checkpoint formats. The repo documents fine-tuning for sentiment, Tunisian-vs-other or Tunisian-vs-Algerian dialect identification, and question answering. It does not publish a ready-to-use machine translation checkpoint. Do not pass a raw TunBERT checkpoint to CTranslate2 or a generation pipeline.

`../plugins/tunberthelper.py` provides a **conditional adapter** for a local, already fine-tuned and converted Hugging Face sequence classifier (safetensors). No classifier is trained, converted, included or downloaded here. Follow upstream fine-tuning and separately convert/export to a compatible local HF classifier with config and tokenizer before using this helper. This helper uses `transformers` and `torch` only when loading a model. No automatic language inference is wired into other plugins, since binary classifiers cannot reliably identify all dialects.

```python
from tunberthelper import TunBERTDialectHelper

helper = TunBERTDialectHelper()
# Example labels only: replace with the exact labels in your trained config.
if helper.loadModel('models/tunbert-classifier', label_map={'TUN': 'aeb', 'OTHER': ''}):
    prediction = helper.predict('شنوة تعمل اليوم؟', min_confidence=0.8)
    print(prediction)
else:
    print(helper.lastError)
```

Empty mapped codes mean abstain (e.g. non-Tunisian is not necessarily MSA). Below threshold also returns an empty language. `detect()` returns the mapped code or `''`. `predict()` returns `{label, language, score}` or `{}` on error. Scores are model outputs, not calibrated certainty. Arabic script only; Arabizi should be converted first. The adapter checks the configured architecture and missing/mismatched checkpoint weights to prevent a randomly initialized classification head from being mistaken for a trained model. Actual fine-tuned model inference remains untested. Review upstream license and terms, especially research-only datasets, before use.

## Tests

`python -m unittest discover -v` — 55 tests passed in the provided environment (44 V9 + 11 new). Local CSV/JSONL fixtures and real loopback HTTP request verified; optional Parquet reader, native aaransia, HF download and classifier calls mocked. Existing APIs are also mocked. The actual dataset could not be downloaded (runtime network unavailable), pyarrow/aaransia/transformers not installed, no trained TunBERT classifier or live 3aransia server supplied. No claim of perfect translation or actual model accuracy is made.
