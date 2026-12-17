# AutoPyTranslator

<p align="center">
  <img src="assets/banner.svg" alt="AutoPyTranslator: translate Python apps and projects automatically, with the provider and model of your choice" width="100%">
</p>

Translate Python apps and projects automatically, with the **translation provider, model and options of your choice**.
Works on **Python 2.7 and Python 3** (tested on 2.7, 3.5, 3.6, 3.12, 3.13 and 3.14).

- **Command line**: scan a project, find its user-visible strings, and write translations into JSON catalogs (or translated copies, or in place).
- **Python library**: `AutoTranslate` translates strings at runtime inside your own app and caches every result, so each string is translated once.
- **Providers**: every plugin in `autopytranslator/providers/plugins` is usable: `deep_translator` (default, model `google`), **AgentRouter**, **NVIDIA** (default model Nemotron 3 Ultra), OpenRouter, OmniRoute, Gemini, Ollama, LibreTranslate, Argos, `translators`, `translatepy`, ... Drop a new plugin file in and it is picked up.

```
python install.py
autopytranslator translate myapp/ --from en --to ar,fr
```

---

## Contents:

1. [Install](#install)
2. [Quick start](#quick-start)
3. [Choosing provider, model and options](#choosing-provider-model-and-options)
4. [Providers](#providers) (including [AgentRouter](#agentrouter))
5. [Which strings are translated](#which-strings-are-translated)
6. [Output modes](#output-modes)
7. [Using translations in your app](#using-translations-in-your-app)
8. [Configuration file](#configuration-file)
9. [Command reference](#command-reference)
10. [Placeholders and safety](#placeholders-and-safety)
11. [Arabic dialects](#arabic-dialects)
12. [Writing your own provider](#writing-your-own-provider)
13. [Python versions](#python-versions)
14. [What changed in 2.0 (and in the providers folder)](#what-changed-in-20)
15. [Development](#development)
16. [Support](#support)
17. [Credits and license](#credits-and-license)

---

## Install:

Install the core, then add the translation providers you want as *extras*. Each extra installs exactly the packages that provider needs:

```bash
pip install autopytranslator                        # core only (requests): the HTTP / LLM gateways work
pip install "autopytranslator[deep-translator]"     # the default provider (google, mymemory, deepl, ...)
pip install "autopytranslator[ctranslate2]"         # local CTranslate2 models (+ sentencepiece)
pip install "autopytranslator[ctranslate2,ollama]"  # several at once
pip install "autopytranslator[all]"                 # every provider
```

| Extra | Installs | Provider |
|---|---|---|
| `deep-translator` | `deep-translator` (Python 3.7+) | `deep_translator` (**default**) |
| `ctranslate2` | `ctranslate2`, `sentencepiece` | `ctranslate2` |
| `argostranslate` | `argostranslate` | `argostranslate` |
| `translatepy` | `translatepy` | `translatepy` |
| `translators` | `translators` | `translators` |
| `translatorai` | `translatorai` | `translatorai` |
| `aaransia` | `aaransia` | `aaransia` |
| `tunisiancorpus` | `huggingface-hub`, `pyarrow` | `tunisiancorpus` |
| `ollama` | `ollama`, `httpx` | `ollama` |
| `libretranslate`, `agentrouter`, `gemini`, `nvidia`, `omniroute`, `openrouter` | nothing beyond the core (plain HTTP) | the provider of the same name |
| `tunbert` | `transformers`, `torch` | the local TunBERT dialect classifier (not a translation provider; large, so not in `all`) |
| `all` | every extra above except `tunbert` | all (`optional` is the old name of `all`) |
| `dev` | `pytest` (+ `mock` on Python 2) | tests |

Extra names are case- and `-`/`_`-insensitive (`deep_translator` = `deep-translator`); `argos-translate`, `tunisian-corpus` and `libretrans` are accepted too. Packages that do not exist for an old Python are skipped there instead of failing the install.

A provider whose package is missing says so and names its extra, for example `autopytranslator[deep-translator]`. Run `autopytranslator providers` to see which providers are ready and why the others are not.

From a clone of the repository:

```bash
python install.py            # any Python version: installs deep_translator + AutoPyTranslator
python install.py --build    # ... and builds a standalone executable (build_exe.py)
```

`install.py` runs `deeptranslator_setup.py`, then `pip install .`. By hand:

| Python | deep_translator | Command |
|---|---|---|
| 3.7 and newer | from PyPI | `pip install ".[deep-translator]"` |
| 2.7, 3.5, 3.6 | `deeptranslator_setup.py` downloads deep-translator 1.9.0 (SHA-256 checked against PyPI), converts it to old-Python syntax and installs it | `python deeptranslator_setup.py && pip install .` |

Standalone executables (Linux, Windows, macOS; core + the default provider) are attached to every [GitHub release](../../releases).

## Quick start:

Mark the strings your app shows with a translation function. `translate`, `tr`, `_` and `gettext` are detected (configurable):

```python
# myapp/main.py
from autopytranslator import AutoTranslate

tr = AutoTranslate(source_language="en", target_language="fr")
print(tr.translate("Welcome to my program"))
print(tr("Hello, {name}!").format(name="Sam"))
```

**See what would be translated** (no network):

```bash
autopytranslator scan myapp/
```

**Translate** into Arabic and French. This writes `myapp/languages/ar.json` and `fr.json` and does not touch your source files:

```bash
autopytranslator translate myapp/ --from en --to ar,fr
```

Run your app: `AutoTranslate` reads those catalogs, so it works offline from then on. Re-running the command only translates strings that are new or still empty and **never overwrites translations you edited by hand** (use `--retranslate` to force it).

## Choosing provider, model and options:

Defaults: provider **`deep_translator`**, model **`google`**. The first of these that is set wins:

| Priority | How | Example |
|---|---|---|
| 1 | Command-line flags / Python arguments | `-p agentrouter -m gpt-5 -o temperature=0.1` |
| 2 | Interactive menu | `autopytranslator translate myapp/ --to fr -i` |
| 3 | Environment | `AUTOPYTRANSLATOR_PROVIDER`, `AUTOPYTRANSLATOR_MODEL` |
| 4 | Config file | `autopytranslator.json` ([see below](#configuration-file)) |
| 5 | Built-in defaults | `deep_translator` / `google` |

```bash
autopytranslator providers                       # all providers and their status
autopytranslator providers agentrouter           # endpoint, API key variable, how options work
autopytranslator models -p agentrouter           # list the models the provider offers
autopytranslator models -p openrouter --filter claude
autopytranslator languages -p deep_translator -m mymemory
# NVIDIA: no -m needed, the default model is nvidia/nemotron-3-ultra-550b-a55b
autopytranslator translate myapp/ --to ar,fr -p nvidia
# a classic engine of deep_translator
autopytranslator translate myapp/ --to fr -p deep_translator -m mymemory
# an LLM, with options (-o is repeatable; numbers/booleans/JSON are typed automatically)
autopytranslator translate myapp/ --to ar -p openrouter -m openai/gpt-4o-mini \
    -o temperature=0.1 -o "extra_prompt=Keep labels short. Formal tone."
# fallback chain: strings the first provider fails on are retried with the next one
autopytranslator translate myapp/ --to de -p agentrouter -m gpt-5 --fallback deep_translator:google
# quick test of a provider
autopytranslator text "Good morning" --to ja -p ollama -m llama3.1
```

**Interactive menu** (`-i`): lists the providers, then the models of the chosen provider (fetched live when the service supports it), then asks for options. Press Enter to accept the default shown in brackets. If a provider needs an API key and its variable is not set, you are asked for it with hidden input; it is used for that run only and never written to disk.

From Python:

```python
from autopytranslator import AutoTranslate

tr = AutoTranslate(target_language="ar")                                   # deep_translator / google
tr = AutoTranslate(target_language="ar", provider="deep_translator", model="mymemory")
tr = AutoTranslate(target_language="ar", provider="agentrouter", model="gpt-5",
                   provider_options={"temperature": 0.1, "extra_prompt": "Formal tone"},
                   fallbacks=["deep_translator:google"])
tr.set_provider("ollama", "llama3.1")                                      # switch at any time

from autopytranslator.registry import Provider                             # use a provider directly
Provider("openrouter", "openai/gpt-4o-mini").translate("Hello", "en", "fr")
```

How options work: the providers are the original plugins, so an option is passed to the plugin as-is. For chat models that means API fields (`temperature`, `max_tokens`, ...) plus `timeout`, `base_url` (self-hosted gateways) and `extra_prompt`; for `deep_translator` it means the engine's constructor options (`region`, `use_free_api`, `custom_url`, ...). `api_key` and `proxy` are handled for every provider.

## Providers:

The plugins in `autopytranslator/providers/plugins`:

| Provider id | Kind | Default model | API key variable | Notes |
|---|---|---|---|---|
| `deep_translator` | engines | `google` | per engine (`DEEPL_API_KEY`, ...) | **Default.** Models are the engines of your deep_translator version: google, mymemory, pons, linguee, libre, deepl, microsoft, qcri, yandex, papago, ... |
| `agentrouter` | LLM gateway | choose with `-m` | `AGENTROUTER_API_KEY` | [Details below](#agentrouter). |
| `nvidia` | LLM gateway | `nvidia/nemotron-3-ultra-550b-a55b` | `NVIDIA_API_KEY` | [Details below](#nvidia). |
| `openrouter` | LLM gateway | choose with `-m` | `OPENROUTER_API_KEY` | Model ids look like `vendor/model`. |
| `omniroute` | LLM gateway | choose with `-m` | `OMNIROUTE_API_KEY` (optional) | Self-hosted, default `http://localhost:20128/v1`; `-o base_url=...`. |
| `gemini` | LLM | choose with `-m` | `GEMINI_API_KEY` or `GOOGLE_API_KEY` | Gemini API. |
| `ollama` | local LLM | choose with `-m` | `OLLAMA_API_KEY` (cloud only) | Default `http://localhost:11434`; the `ollama` SDK is optional. |
| `libretranslate` | engine | `libretranslate` | `LIBRETRANSLATE_API_KEY` | Your own server: `-o url=http://localhost:5000`. |
| `argostranslate` | offline | | none | needs `pip install "autopytranslator[argostranslate]"` + language packages. |
| `translators` | engines | `bing` | none | needs `pip install "autopytranslator[translators]"` (Python 3). |
| `translatepy` | engines | `google` | none | needs `pip install "autopytranslator[translatepy]"` (Python 3). |
| `ctranslate2`, `aaransia`, `translatorai`, `tunisiancorpus` | specialised | | | kept from 1.x; need their own heavy dependencies (they show as `missing: ...` until installed). |

Provider ids are forgiving: `agentrouter`, `agent_router`, `Agent-Router` and `AgentRouterPlugin` all work. Chat-model providers have no built-in default model on purpose (catalogs change constantly), with one exception: `nvidia` defaults to `nvidia/nemotron-3-ultra-550b-a55b`. List the models of any provider with `autopytranslator models -p NAME`.

### AgentRouter:

[AgentRouter](https://agentrouter.org/) is an OpenAI-compatible gateway (`https://agentrouter.org/v1`) with many models behind one key. The plugin is `providers/plugins/agentrouterplugin.py`, written like the OpenRouter one.

```bash
export AGENTROUTER_API_KEY=sk-...                  # AGENT_ROUTER_TOKEN is accepted too
autopytranslator models -p agentrouter             # see which models your key can use
autopytranslator translate myapp/ --to ar,fr -p agentrouter -m <model-id> -o temperature=0.1
```

```python
tr = AutoTranslate(target_language="ar", provider="agentrouter", model="<model-id>")
```

Troubleshooting:

- **HTTP 401/402/403**: invalid key, no credit, or the gateway rejected the request.
- **HTTP 403 although the key is valid**: AgentRouter may restrict which API clients can call it. This plugin sends an ordinary request and deliberately does **not** imitate other tools. If your key only works from specific clients, check AgentRouter's terms or contact their support, or add `--fallback deep_translator:google`.
- The failover system of the original plugins (several keys / proxies, `apiKeys` and `proxyList`) works for AgentRouter like for the other gateways.

### NVIDIA:

The [NVIDIA API](https://build.nvidia.com/) (`https://integrate.api.nvidia.com/v1`) is OpenAI-compatible. The plugin is `providers/plugins/nvidiaplugin.py`, written like the OpenRouter and AgentRouter ones, and its **default model is `nvidia/nemotron-3-ultra-550b-a55b`**, so `-m` is optional.

```bash
export NVIDIA_API_KEY=nvapi-...                    # create it at https://build.nvidia.com/settings/api-keys
autopytranslator translate myapp/ --to ar,fr -p nvidia                       # Nemotron 3 Ultra
autopytranslator translate myapp/ --to ar,fr -p nvidia -m meta/llama-3.1-70b-instruct
autopytranslator models -p nvidia                  # the models of the NVIDIA catalog
```

```python
tr = AutoTranslate(target_language="ar", provider="nvidia")                  # default model
tr = AutoTranslate(target_language="ar", provider="nvidia", model="meta/llama-3.1-70b-instruct")
```

Nemotron 3 models think before they answer, which costs time and tokens and does not help a translation. So, for Nemotron 3 models only, the plugin sends `chat_template_kwargs={"enable_thinking": false}` unless you pass `chat_template_kwargs` or `reasoning_effort` yourself (`translateKwargs` is respected too). To let the model think: `-o 'chat_template_kwargs={"enable_thinking": true}'`. Other models of the catalog get no extra field. Nothing is sent to NVIDIA except the strings to translate and your key.

## Which strings are translated:

Strings are found with Python's own **tokenizer** (it gives exact positions on every Python version, from 2.7 to the newest), not with regular expressions.

**`--scope calls`** (default, recommended): only the first argument of translation calls such as `tr("...")`, `self.tr("...")`, `_("...")`, `translate("...")`, `gettext("...")`. Change the names with `--function NAME` (repeatable).

**`--scope all`** (the old `--translate-all`): every string literal that looks like human text. Skipped: f-strings, bytes, docstrings (add `--docstrings` to include them), dictionary keys, subscripts, comparisons, `open()`/`getattr()` arguments, identifiers, paths, URLs, e-mails, numbers. This is a heuristic, so review it with `autopytranslator scan --scope all` first.

Files in `.git`, `venv`, `.venv`, `__pycache__`, `node_modules`, `build`, `dist` and the output folders are skipped; add more with `--exclude "tests/*"`. A file that cannot be decoded or tokenized is reported and skipped, never half-processed. Any line-ending style works (including old Mac CR-only files such as `miniapp.py`).

## Output modes:

| Mode | Command | What happens |
|---|---|---|
| `json` (default) | `--mode json` | Writes `<output>/languages/<lang>.json`. **Your sources are never modified.** |
| `clone` | `--mode clone` | Writes translated copies of the project to `<output>/translations/<lang>/...`. Sources untouched. |
| `inplace` | `--mode inplace -y` | Rewrites the files themselves. One target language only, `.bak` backups unless `--no-backup`, and it asks for confirmation (or needs `--yes`). |

`--output-path DIR` changes where catalogs and clones go (default: next to the target).

`inplace` is **not idempotent**: running it twice translates already-translated text. Use it for one-way conversions, with version control. In every rewriting mode: new literals are verified by evaluating them again; the whole file is compiled before it is written (when the original compiles on the running Python); the original quote style, encoding (`# coding:`), BOM, line endings and file permissions are kept; a `# coding=utf-8` line is added if translations introduced non-ASCII text into a file without one (Python 2 requires it); strings that failed to translate are left as they were. `--dry-run` shows what would happen without contacting any provider or writing anything.

## Using translations in your app:

```python
from autopytranslator import AutoTranslate

tr = AutoTranslate(
    source_language="en",          # language your strings are written in
    target_language="fr",
    language_dir="languages",      # folder with <lang>.json catalogs
)

tr.translate("Save")               # catalog -> (provider if allowed) -> original text
tr("Save")                         # shorthand
tr.translate_many(["Open", "Close"])
tr.set_language("ar")
tr.available_languages()           # {'ar': 'Arabic', 'fr': 'French'}
tr.last_error                      # why the last translation failed, if it did
```

- Lookup order: catalog first, then the provider (new results are saved to the catalog).
- `auto_translate=False`: never contact a provider (use only the shipped catalogs; recommended for released apps).
- `strict=True`: raise `ProviderError` instead of returning the original text on failure. By default an app never crashes because a translation service is down.
- `tr.save_settings()` stores language, provider, model and options in `languages/default.json`. **API keys are never stored**; use environment variables.
- The 1.x API still works: `setTranslationTo()`, `currentLanguage()`, `defaultLanguage()`, `definedLanguages()`, `setProperty()`, `update()`, the `translateTo` and `createJsonFile` attributes, and the old constructor arguments (`transFrom`, `transTo`, `platform`, `apiKey`, `proxies`, `lngDir`, `createJsonFile`). Your old `miniapp.py` runs unchanged.

Catalog format (`languages/fr.json`): flat, UTF-8, hand-editable, in a stable order. An empty value means "not translated yet":

```json
{
  "Welcome to my program": "Bienvenue dans mon programme",
  "Save": ""
}
```

## Configuration file:

`autopytranslator.json` in the working directory (or `--config FILE`, or `~/.config/autopytranslator/config.json`; `.toml` is read too when `tomllib`, `tomli` or `toml` is available).

```json
{
  "provider": "agentrouter",
  "model": "<model-id>",
  "source": "en",
  "targets": ["ar", "fr"],
  "fallbacks": ["deep_translator:google"],
  "scope": "calls",
  "exclude": ["tests/*"],
  "providers": {
    "agentrouter": {"temperature": 0.1, "extra_prompt": "Desktop app UI. Keep labels short."},
    "deep_translator": {"model": "mymemory"}
  }
}
```

Put API keys in environment variables, not in this file.

## Command reference:

```
autopytranslator translate TARGET --to LANGS [--from LANG] [--mode json|clone|inplace]
                           [--output-path DIR] [--scope calls|all] [--function NAME]
                           [--docstrings] [--exclude GLOB] [--retranslate] [--dry-run]
                           [--workers N] [--no-protect] [--no-backup] [-y]
autopytranslator scan TARGET [--scope ...] [--json]
autopytranslator providers [NAME]
autopytranslator models    [--filter TEXT]
autopytranslator languages
autopytranslator text "TEXT" --to LANG [--from LANG]

provider flags (translate, text, models, languages):
  -p/--provider  -m/--model  -o/--option KEY=VALUE  --api-key  --proxy  --timeout
  --fallback PROVIDER[:MODEL]  -i/--interactive  --config FILE  --plugin MODULE  -v/-q
```

`--to all` translates into every language the provider can list. `--workers N` sends N requests in parallel (default 1, kind to free endpoints). Exit codes: `0` success, `1` finished with failures (details are printed), `2` configuration/usage error. `python -m autopytranslator ...` works as well.

## Placeholders and safety:

- **Placeholders**: `{name}`, `{0:>5}`, `%s`, `%(name)s`, `%d%%` and HTML tags are shielded from classic MT engines and checked after every translation, for every provider. If a placeholder was lost or changed, that string is **kept in the original language and reported** rather than shipping a broken format string.
- **Whitespace and lines**: leading/trailing whitespace is preserved; multi-line strings are translated line by line for classic engines.
- **Secrets**: keys come from environment variables (or `--api-key`, which is visible in shell history, so prefer the environment). Keys are never written to settings or catalogs and the plugins redact them from error messages.
- **Network**: authentication errors stop the run instead of retrying every string; rate limits (HTTP 429) and server errors are retried with back-off.
- **Privacy**: translating sends your strings to the chosen provider. Use `ollama`, `argostranslate` or a self-hosted `libretranslate` to keep text on your machine.

## Arabic dialects:

The chat-model providers translate to and from dialects: `aeb` Tunisian (Derja), `ary` Moroccan (Darija), `arq` Algerian, `ayl` Libyan, `arz` Egyptian, `apc` Levantine, `afb` Gulf, `acm` Iraqi, and more (`autopytranslator languages -p openrouter` lists the codes; names such as `Tunisian Derja` are accepted). Add `-Latn` for Latin-script Arabizi, for example `--to aeb-Latn`. Classic MT engines do not know dialects and report a clear error pointing you to an LLM provider.

## Writing your own provider:

Exactly as before: add a `TranslatorPlugin` subclass to a file in `autopytranslator/providers/plugins/` (look at `openrouterplugin.py`, 13 lines). Or keep it outside the package:

```python
# my_plugin.py
from autopytranslator.providers.translatorplugin import TranslatorPlugin
from autopytranslator import providers

class MyPlugin(TranslatorPlugin):
    def translate(self, *args, **kwargs):          # (text, source, target, **options)
        self.lastError = ''
        text, source, target = args[0], args[1], args[2]
        return my_client.translate(text, source, target)   # or set self.lastError and return ''

providers.AVAILABLE_PLUGINS['MyPlugin'] = MyPlugin
```

Use it with `autopytranslator translate myapp/ --to fr --plugin my_plugin -p my`.

## Python versions:

| Python | Status |
|---|---|
| 2.7 | tested (2.7.15) with the converted deep-translator 1.9.0; `translators`/`translatepy` are Python 3 only |
| 3.5, 3.6 | tested (3.5.5, 3.6.15) with the converted deep-translator 1.9.0 |
| 3.7 - 3.11 | not run here; the code uses nothing version specific |
| 3.12, 3.13, 3.14 | tested (3.12.3, 3.13.18, 3.14.10) |
| 2.6, 3.0 - 3.4 | not supported (the 1.x code needed 2.7 features as well) |

All 133 tests pass on every tested version, and an end-to-end run (real HTTP against a local OpenAI-compatible server: scan, translate, re-run with zero requests, in-place rewrite with non-ASCII text) was done on 2.7, 3.12 and 3.14.

## What changed in 2.0:

The application around the providers was rewritten; the **providers folder was kept**: the plugin architecture, the plugin files and the folder layout are yours. Only genuine defects were fixed there (18 existing files, 2 to 30 changed lines each, line endings preserved; `translatorplugin.py`, `plugins/__init__.py`, `requirements.txt` and `docs/` are untouched), plus the new AgentRouter and NVIDIA plugins:

| File | Fix |
|---|---|
| `providers/__init__.py` | Discovery found **no plugins at all** (see next line); it printed a warning per missing optional dependency and hid the real import error; it found nothing in a PyInstaller executable. Now: errors are kept in `DISCOVERY_ERRORS` (quiet), the real cause is reported, frozen apps work. |
| every `plugins/*plugin.py` | `from .translatorplugin import ...` pointed at a module that is one level up, so every plugin silently imported a *second copy* of `TranslatorPlugin` and `issubclass()` never matched. Now `from ..translatorplugin import ...`. |
| `translatorbase.py` | looked the package up as `import_module('__init__')` (fails when installed), called `obj.parse()` which no plugin has (now `translate()`), left a debug `print`. |
| `plugins/_llmapi.py` | Python 2 / <3.5 syntax error (two `**` in one call), `str.casefold`, wrong `urlsplit` import, `re` without `UNICODE` (every Arabic alias collapsed to an empty string on Python 2); corrupted `u'` fragments: `' (u'` instead of `' ('` (names such as `Moroccan Arabic (Darija) (uالدارجة...)`), a `split(u' (u')` that never matched, and the prompt text `tone, uline breaks`. |
| `plugins/_failover.py` | wrong `urlsplit` import on Python 2; `exc.__cause__` does not exist on Python 2. |
| `plugins/deeptransplugin.py` | `inspect.signature` does not exist on Python 2 (fallback to `getargspec`). |
| `plugins/ollamaplugin.py` | the optional `ollama`/`httpx` SDK was imported unconditionally, so the default REST backend was unavailable without it; `urlsplit` import. |
| `plugins/translatorsplugin.py` | importing `translators` geolocated your IP over the network; the region is now preset. |
| `plugins/argostransplugin.py`, `libretransplugin.py` | `u', u'.join(...)` produced option lists such as `a, ub, uc`. |
| `plugins/ctr2plugin.py`, `tunberthelper.py`, `tunisiancorpusplugin.py` | keyword-only arguments (`*,`) and `os.fspath` / `FileNotFoundError` do not exist on Python 2. |
| `plugins/agentrouterplugin.py` | **new**: AgentRouter. |
| `plugins/nvidiaplugin.py` | **new**: NVIDIA API, default model `nvidia/nemotron-3-ultra-550b-a55b`. |

Outside the providers folder (rewritten): the language table (`countryLanguage.py` was a list of tuples with duplicates and country codes, so `languages['en']` raised `TypeError`), `AutoPyTranslator.py` (`translate()` crashed unless `update()` was called first; the API key was stored in clear text and never read back), `__main__.py` (the output-mode numbers were swapped: the default mode **overwrote your source files** and `directly` was always refused), the regex string extraction, `install.py`, `deeptranslator_setup.py` (broken `pip._internal` and `check_call(... shell=False)` calls, `u'` corruptions that turned every converted f-string into `.format(uname)`), `build_exe.py` (was `build.py`), `setup.py` (it did not list the `providers` package).

### Migrating from 1.x:

| 1.x | 2.0 |
|---|---|
| `--output-mode json-file/clone/directly` | `--mode json/clone/inplace` (`json` never modifies sources) |
| `--platform GoogleTranslator` | `-p deep_translator -m google` (`--platform` is still accepted) |
| `--to-languages`, `--from-language`, `--apikey`, `--translate-all` | still accepted |
| `-v` = version | `-V` = version, `-v` = verbose |
| `--attached-quotes`, `--attached-symbols` | removed (strings are found with the real tokenizer) |
| `autopytranslator file.py ...` | still works (means `translate`) |
| catalog keys lower-cased | exact source text (old catalogs are still read) |

## Development:

```bash
python -m pytest tests          # Python 3 or Python 2.7: pip install "pytest<5" mock
```

### Releasing:

Bump `autopytranslator/version.py`, add a `## X.Y.Z` section to `CHANGELOG.md`, commit, then:

```bash
git tag vX.Y.Z && git push origin vX.Y.Z
```

[`release.yml`](.github/workflows/release.yml) runs the tests, builds the sdist, the wheel and the standalone executables, creates the GitHub release (notes taken from the changelog, files and `SHA256SUMS.txt` attached) and uploads to PyPI. Run it again from *Actions > Release > Run workflow* with the tag to re-release: the release's files are replaced and PyPI files that already exist are skipped. It never reads `.gitignore` and stops early if a file the release needs is ignored or untracked. PyPI uses [trusted publishing](https://docs.pypi.org/trusted-publishers/) (no token): add a publisher for this repository, workflow `release.yml`, environment `pypi`; or set a `PYPI_API_TOKEN` secret instead.

Local build: `python -m pip install build && python -m build` (`build_exe.py` builds the executable, it is not the PyPA `build`).

The tests cover language resolution, placeholder safety, tokenizer-based extraction and rewriting (non-ASCII offsets, CRLF, quotes, encodings, hostile translations), catalogs, the original plugins with mocked HTTP (including AgentRouter's URL, authentication, key variables and error handling), the fallback engine, runtime behaviour including the 1.x API, all output modes and the CLI, and regression tests for every fix in the providers folder.

## Support:

If PyFreeRdpApp is useful to you, feel free to support its development:

<p>
  <a href="https://ba9chich.com/fr/IninouUsama"><img src="https://img.shields.io/badge/ba9chich-Support%20me-E4002B?style=for-the-badge" alt="Support me on ba9chich"></a>
  <a href="https://ko-fi.com/usamatn"><img src="https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white" alt="Buy me a coffee on Ko-fi"></a>
</p>

- **ba9chich:** [ba9chich.com/fr/IninouUsama](https://ba9chich.com/fr/IninouUsama)
- **Ko-fi:** [ko-fi.com/usamatn](https://ko-fi.com/usamatn)

Thank you :)

## Credits and license:

Built on [deep-translator](https://github.com/nidhaloff/deep-translator) by Nidhal Baccouri (see `translator.json` for the other libraries and services). Gateways: [AgentRouter](https://agentrouter.org/), [NVIDIA API](https://build.nvidia.com/), [OpenRouter](https://openrouter.ai/) and OmniRoute.

Author: Usama Aininou. Licensed under the [MIT License](LICENSE).
