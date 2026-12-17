# Translation plugins V6

Three new direct subclasses of `TranslatorPlugin`, with a shared internal REST helper `../plugins/_llmapi.py`. All V5 files are unchanged. Use these four new Python files together in the existing plugin directory. `requests` is the only additional dependency for these three adapters (already used by LibreTranslate). No SDKs, path manipulation, or automatic installations.

## API and model selection

| Plugin | API base | Environment key fallback |
| --- | --- | --- |
| `geminiplugin.GeminiPlugin` | `https://generativelanguage.googleapis.com/v1beta` | `GEMINI_API_KEY`, then `GOOGLE_API_KEY` |
| `openrouterplugin.OpenRouterPlugin` | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` |
| `omnirouteplugin.OmniRoutePlugin` | `http://localhost:20128/v1` | `OMNIROUTE_API_KEY` |

`OpenRoutePlugin` is an alias of `OpenRouterPlugin`. OpenRoute is interpreted as OpenRouter, not the map-routing API. OmniRoute refers to cheaper-inference/OmniRoute. A running gateway with configured providers is required. No provider is selected automatically by the plugins: choose a model ID explicitly. `auto` is accepted for OmniRoute when the server has an eligible route. On OpenRouter use a valid provider/model identifier or a server-supported routing alias. For Gemini use the model ID (optionally prefixed with `models/`). Discovery returns catalog IDs, not a guarantee of chat/text capability or access to every model.

```python
from geminiplugin import GeminiPlugin

p = GeminiPlugin(apiKeys=['YOUR_KEY'], languageSource='en', languageTarget='fr')
models = p.refreshModels(timeout=15)
print(models, p.lastError)
# Choose a text-generation model from the returned catalog.
p.model = 'YOUR_GEMINI_MODEL_ID'
print(p.translate(text='Hello world!', temperature=0.2, max_output_tokens=1024))
```

```python
from openrouterplugin import OpenRouterPlugin

p = OpenRouterPlugin(model='YOUR_PROVIDER/MODEL', apiKeys=['YOUR_KEY'])
print(p.translate('Hello world!', 'en', 'fr', temperature=0.2, max_tokens=1024,
                  provider={'allow_fallbacks': False}, timeout=60))
```

```python
from omnirouteplugin import OmniRoutePlugin

p = OmniRoutePlugin(model='auto', apiKeys=['YOUR_GATEWAY_KEY'])
print(p.refreshModels())
print(p.translate('Hello world!', 'en', 'fr', base_url='http://localhost:20128/v1',
                  temperature=0.2, max_tokens=1024))
```

## Shared behavior

- The inherited constructor only handles the existing base properties. Backend parameters belong to `translate()` or `refreshModels()`; nothing is sent or loaded in the constructor.
- `translate(text, source, target, **kwargs)` and `translate(text=..., languageSource=..., languageTarget=..., model=...)` update the corresponding inherited properties. Keyword values override positional ones. No arguments uses current state.
- `api_key` in the call takes precedence over the first nonblank inherited `apiKeys` entry (a string is also accepted), then the provider's environment variable. Empty explicit keys suppress inherited/environment credentials. Gemini and OpenRouter translation require a key; OpenRouter model discovery and OmniRoute can omit one if the server allows it. No automatic key rotation, retries or cross-provider fallback is implemented by these adapters. Server-side routing may still occur.
- `timeout` defaults to 60 seconds (requests connect/read timeout, not a total execution deadline), `proxies` defaults to the first inherited proxy dictionary. Explicit proxies override the inherited list. Standard TLS validation is retained, redirects are not followed, and HTTP is allowed only for loopback. Gemini and OpenRouter endpoints are fixed; only OmniRoute accepts a custom HTTPS remote base URL (including `/v1`). Use only a trusted gateway, since the key and text are sent to it.
- The return value is a translated string, or `''` on error with `lastError` populated. Whitespace-only input and identical source/target return the original text without an API request. Previous error state is cleared on the next operation. Error reporting uses safe messages and HTTP status codes, without raw response bodies or request URLs. The model output is returned verbatim; LLM output can still contain errors or unwanted commentary. No guarantee of translation quality.
- `refreshModels()` returns model IDs and updates `models` on success; preserves the previous catalog on failure. Gemini supports paginated catalogs and filters for `generateContent`; chat catalogs filter known non-text modalities when metadata is present. No service provides an exhaustive translation language catalog, so use `setLanguages(model, ['en','fr',...])` if needed. `languageSource='auto'` instructs the LLM to detect the language, not a separate detection endpoint.
- API calls send source text and language instructions to the selected provider/gateway; costs and privacy policies depend on the model and provider. OmniRoute can forward text to external providers. Don't include confidential text without appropriate authorization.

## Native options

All options are passed at the call site. For example:

```python
p.translate(translateKwargs={'temperature': 0.2, 'max_tokens': 1024}, timeout=30)
```

For Gemini, use native REST `generationConfig={'temperature': 0.2, 'maxOutputTokens': 1024}` or `generation_config` with the same REST fields. Convenience options `temperature`, `top_p`, `top_k`, `max_output_tokens`, `stop_sequences` map to native REST names. Other compatible REST request fields can be passed as keyword arguments. For OpenRouter/OmniRoute, pass native chat options such as `temperature`, `top_p`, `max_tokens` and `stop`; OpenRouter also accepts `provider`, `http_referer` and `app_title`. Supported parameters vary by model and gateway. Streaming, multi-candidate output, overriding the constructed prompt/messages, tools and structured output are not supported by these string-returning adapters. For partial/filtered/non-text completion results, the adapter reports an error instead of returning an incomplete translation.

## Testing

`python -m unittest discover -v`

25 tests (12 new mock tests and 13 V5 tests). Tests verify request shape, auth headers, key precedence, configuration routing, pagination, error handling, model catalog preservation, non-text rejection, constructor behavior and inherited contract. Real Google/OpenRouter API and running OmniRoute gateway have not been tested; valid credentials, model IDs and gateway configuration are needed.

## Upstream references

- Gemini: https://ai.google.dev/api/generate-content and https://ai.google.dev/api/models
- OpenRouter: https://openrouter.ai/docs/api/api-reference/chat/send-chat-completion-request and https://openrouter.ai/docs/api/api-reference/models/get-models
- OmniRoute: https://github.com/cheaper-inference/OmniRoute and https://github.com/cheaper-inference/OmniRoute/blob/main/docs/reference/API_REFERENCE.md
