# Translation plugins V7 — Tunisian Derja

V7 adds prompt-based Tunisian Arabic support to GeminiPlugin, OpenRouterPlugin
(and its OpenRoutePlugin alias), and OmniRoutePlugin. Replace the three LLM
plugin files and `../plugins/_llmapi.py` together. All seven non-LLM plugins and the base
class are unchanged. No new dependencies or constructor options.

## Language identifiers

- `aeb`: Tunisian Arabic (Derja), Arabic-script output. Source accepts Arabic
  script and common Arabizi spellings.
- `aeb-Latn`: Tunisian Arabic in Latin-script Arabizi. Use this explicitly as
  source when converting Arabizi into Arabic script (`aeb`).
- `ar-TN`, `aeb-Arab`, `Derja`, `Tunisian Arabic`, `Arabic (Tunisia) / Derja`,
  and `الدارجة التونسية` are accepted aliases for `aeb`.
- `ar-TN-Latn` and `Tunisian Arabizi` are accepted aliases for `aeb-Latn`.
- Plain `ar` is not treated as Tunisian Derja.

For example (choose an existing text model and set credentials as in V6):

```python
from geminiplugin import GeminiPlugin

p = GeminiPlugin(model='YOUR_GEMINI_MODEL_ID', apiKeys=['YOUR_KEY'])
print(p.translate('How are you?', 'en', 'aeb'))
print(p.translate('شنوّة أحوالك؟', 'aeb', 'fr'))
print(p.translate('شنوّة أحوالك؟', 'aeb', 'aeb-Latn'))
print(p.getLanguages(p.model))
```

The language choices are automatically merged into the `getLanguages(model)`
result, preserving caller-configured languages. `getLanguages()` returns a
mapping of configured, discovered and selected model IDs to their language
lists. These are copies, so use `setLanguages` to change configured languages.
With no model selected/discovered/configured, the mapping is empty, but a
specific model query always includes the Derja codes. These choices are
prompt-supported, not a provider-verified language capability catalog.

Identical source/target aliases return the original input without an API call.
Different script identifiers permit conversion. The prompts request authentic
Tunisian vocabulary and grammar, appropriate loanwords and preservation of
meaning, tone and formatting. They explicitly distinguish Tunisian Arabic
from MSA and other dialects. Translation quality remains model-dependent.

V6 API options, credentials, error handling and endpoints remain unchanged.

## Verification

Run `python -m unittest discover -v`. All 31 tests passed (25 prior tests and
6 new test methods with per-provider and alias checks). These are mocked API
checks; actual translation fluency and script compliance require real API
calls with an appropriately capable model.
