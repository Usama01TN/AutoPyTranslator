# Translation Plugins V9 — Extra translation instructions

Adds `extraPrompt` to `TranslatorPlugin`. All ten plugins inherit its property,
`getExtraPrompt()` and `setExtraPrompt()`. Only the Gemini, OpenRouter and
OmniRoute adapters apply the instructions during translation. Existing non-LLM
adapters are unchanged and do not use the stored prompt.

## Usage

```python
from geminiplugin import GeminiPlugin

plugin = GeminiPlugin(model='YOUR_GEMINI_MODEL_ID', apiKeys=['YOUR_API_KEY'],
                      languageSource='en', languageTarget='aeb',
                      text='Your internet connection is unstable.',
                      extraPrompt='Use natural Tunisian Derja; keep technical terms in English.')
print(plugin.translate())
plugin.setExtraPrompt('Use a professional tone.')
print(plugin.getExtraPrompt())
print(plugin.translate(extraPrompt='Use a friendly tone.', temperature=0.2))
print(plugin.translate(extraPrompt=''))  # Disable stored instructions for this call.
plugin.extraPrompt = None  # Clear stored instructions.
```

- Default stored prompt: empty string. The new constructor argument is appended
  after `lastError` (index 9), so all original positional arguments are preserved.
- The property accepts strings or None; other types raise TypeError.
- `translate(extraPrompt=...)` or `translate(extra_prompt=...)` overrides the
  stored prompt for the call only. Omit it or use None to inherit the stored
  value. Empty or whitespace-only strings disable it for the call. Do not pass
  both spellings. `translateKwargs` also accepts these options; top-level values
  override nested values of the same name. Invalid per-call values set
  `lastError` and return an empty string before issuing an HTTP request.
- Extra instructions are appended to the system prompt, not inserted into the
  user/source text or sent as unknown REST fields. They are intended to refine
  the translation (tone, terminology, audience, formatting, etc.) without
  changing the selected language, script, meaning or translation-only contract.
  These constraints are prompt instructions, not guaranteed enforcement by the LLM.
- Existing dialect instructions and all 62 language identifiers remain intact.
- Same-language requests still return the input unchanged if no extra prompt
  is active. With a nonblank extra prompt, they call the API to allow style or
  register changes. Blank source text never requires an API call.
- Stored extra instructions are not sent during model discovery. Instructions
  and source text are sent to the configured provider for translation; do not
  put credentials or other secrets in a prompt.

## Updated files

`../translatorplugin.py`, `_llmapi.py`, `geminiplugin.py`. OpenRouter and OmniRoute
pick up the feature from the existing shared `chat_translate` helper without
changes to their own modules. The other seven plugin files remain unchanged.

## Tests

Run `python -m unittest discover -v`. All 44 offline tests passed (36 existing,
8 new). Coverage includes inherited property, positional compatibility, all
three request formats, prompt overrides and validation, dialect instructions,
same-language behavior, and model discovery. No new dependencies, no pathlib
imports or Path calls. Live API calls and actual translation quality have not
been tested.
