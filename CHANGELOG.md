# Changelog

## 2.0.0:

The application around the providers was rewritten; the providers folder was kept and only fixed. See the README
section "What changed in 2.0" for the file-by-file list.

### Added:

- Install extras, one per provider: `pip install "autopytranslator[ctranslate2]"`, `[deep-translator]`, `[argostranslate]`,
  `[translatepy]`, `[translators]`, `[translatorai]`, `[aaransia]`, `[tunisiancorpus]`, `[ollama]`, the HTTP gateways, `[all]`
  (`[optional]` is kept as its old name), `[tunbert]` and `[dev]`. The table lives in `autopytranslator/extras.py`;
  `setup.py` and the error messages both read it. A missing provider now names the extra to install
  (`autopytranslator providers` shows it too), and the default provider no longer shows "ready" without its package.
- Release automation: `.github/workflows/ci.yml` (tests on Python 3.8 to 3.14, wheel / sdist check, every extra must resolve) and
  `release.yml` (tag `vX.Y.Z` or manual run: GitHub release with sdist, wheel, executables for Linux / Windows / macOS and
  checksums, then PyPI through trusted publishing); `pyproject.toml`; Dependabot for the actions.
- Brand assets in `assets/`: icon (SVG, ICO, PNG sizes), transparent mark, README banner and GitHub social preview,
  plus the generator `assets/make_assets.py`; `build_exe.py` uses the icon for Windows executables.
- Choose provider, model and options by command-line flags, interactive menu (`-i`), environment, config file
  or Python arguments. Defaults: provider `deep_translator`, model `google`.
- AgentRouter provider (`providers/plugins/agentrouterplugin.py`).
- NVIDIA API provider (`providers/plugins/nvidiaplugin.py`), default model `nvidia/nemotron-3-ultra-550b-a55b`;
  reasoning is switched off by default for Nemotron 3 models (translation does not need it) and can be re-enabled.
- The providers are actually used by the application (before, deep_translator was hardcoded and the plugin
  system was never called). Fallback chains (`--fallback`), `autopytranslator providers | models | languages |
  text | scan` commands, `--dry-run`, parallel workers.
- Python 2.7 and Python 3.5 to 3.14 support, checked on real interpreters; `deeptranslator_setup.py` installs a
  converted deep-translator on Python < 3.7.
- Tokenizer-based string extraction (`--scope calls|all`), verified source rewriting, placeholder protection.
- Tests (133) that run on every supported Python.

### Fixed:

- `compat.makedirs` called itself (infinite recursion) so every command that creates a folder failed; `echo` and the CLI
  looked up `sys.stdout` / `sys.stderr` / `sys.stdin` at import time, so redirected or captured streams were ignored.
- `build.py` used the function `platform.system` instead of its result, so the Windows icon and the UPX folder were never used.
  It is renamed `build_exe.py` because `python -m build` (the PyPA packaging tool) ran it instead of building the package.
- `--output-mode` numbers were swapped: the default mode overwrote source files, `directly` was always refused.
- `AutoTranslate.translate()` crashed unless `update()` was called; `languages['en']` raised TypeError; the language
  table had duplicates and country codes; the API key was stored in clear text and never read back.
- Plugin discovery found no plugins (plugins imported a second copy of `TranslatorPlugin`); `TranslatorBase`
  called a method that does not exist; the frozen executable found no plugins.
- Python 2 / old Python breakage in the plugins (syntax errors, `casefold`, `inspect.signature`, `urlsplit`,
  `__cause__`, `os.fspath`, `FileNotFoundError`, `re` without `UNICODE`).
- Corrupted `u'` fragments in the plugins and in `deeptranslator_setup.py` (prompt text "tone, uline breaks",
  dialect labels "(uالدارجة...", `u', u'.join` option lists, `.format(uname)` after f-string conversion).
- `setup.py` did not include the `providers` package; the converter's `pip._internal` and `shell=False` calls.

### Changed:

- `pip install autopytranslator` installs only `requests`; `deep-translator` (the default provider) is now the
  `deep-translator` extra instead of a hard requirement. `.gitignore` also ignores `.idea/` and never ignores release files.
- `-v` is now `--verbose`; the version flag is `-V`.
- Catalog keys are the exact source text (old lower-cased catalogs are still read).
- Plugin discovery no longer prints a warning per missing optional dependency; reasons are in
  `autopytranslator.providers.DISCOVERY_ERRORS` and shown by `autopytranslator providers`.
