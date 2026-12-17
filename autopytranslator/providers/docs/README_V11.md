# V11 — API key and proxy failover

All existing V10 translation and resource interfaces are retained. `../plugins/_failover.py`
is a new required internal helper. No new dependencies; no pathlib or sys.path
changes. All configuration is applied at operation time, not plugin construction.

```python
from openrouterplugin import OpenRouterPlugin
plugin = OpenRouterPlugin(
    model='your-provider/your-model',
    apiKeys=['KEY_1', 'KEY_2', 'KEY_3'],
    proxyList=[
        {'http': 'http://10.10.1.10:3128', 'https': 'http://10.10.1.10:1080'},
        {'http': 'http://20.20.1.10:3128', 'https': 'http://20.20.1.10:1080'},
    ],
)
result = plugin.translate('Hello', 'en', 'aeb', timeout=30)
print(result or plugin.lastError)
```

## Rules

* The two ordered pools are independent. Start at index zero for each new operation.
  A recognized credential rejection (HTTP 401/402/403; Gemini's structured invalid
  or expired API-key HTTP 400; supported SDK authorization errors) advances the key.
  A proxy error (HTTP 407, Requests ProxyError, ConnectTimeout) advances the proxy.
  Retain the other index. Successful choices persist through pagination of one
  model-discovery operation, but not across separate operations.
* The maximum number of attempts per request is K+P-1 after duplicates are removed
  (empty pools are represented by one default entry). No circular retry, no fallback
  to a direct connection after the configured proxy list is exhausted. An explicitly
  empty mapping or list opts out of the configured proxy pool; normal library or
  environment proxy behavior still applies. Keep both schemes in each dictionary
  if both need proxying. No global monkey patches or environment modifications.
* HTTP 429, unrelated HTTP 400, server 5xx, TLS failures, read timeouts and ambiguous
  generic connection failures stop rather than resend a possibly charged request or
  bypass provider restrictions. Other unclassified SDK exceptions also stop.
  This is failover for legitimate alternate credentials and connection failures,
  not a rate-limit avoidance mechanism. Respect provider terms and retry-after.
* Explicit `api_key='...'` / `proxies={...}` replaces the relevant stored pool for
  that call. Explicit `api_key=[...]` / `proxies=[...]` supplies a temporary pool
  in supported adapters. Configured lists are not reordered or mutated. LLM key
  environment variables are used only if there are no stored or explicit keys.
  The timeout is per attempt, not a global deadline.
* On exhausted failover return the existing failure result (`''` for translations,
  `[]` for list discovery) and set `lastError`. Error messages from LLM and SDK
  adapters avoid raw provider responses and credentials; LibreTranslate redacts
  configured keys and proxy secrets from exceptions.

## Coverage

| Plugin | Key failover | Proxy failover |
|---|---|---|
| Gemini, OpenRouter, OmniRoute | Yes | Yes |
| LibreTranslate | Yes (translation) | Yes (translation/languages) |
| Deep Translator | Providers with a single native `api_key` | Google, MyMemory, Microsoft, Pons, Linguee, Yandex |
| Translators | No common native key option | Translation, where Requests exceptions are exposed |
| TranslatePy | No common native key option | Translation, using one fresh Request/session per proxy, supporting different HTTP/HTTPS URLs |
| 3aransia API | No documented key option | Yes |
| TranslatorAI | Unsupported by upstream | Unsupported by upstream |
| CTranslate2, Argos, local 3aransia, corpus, TunBERT | Not applicable to inference | Not applicable to inference |

Deep Translator refuses a configured proxy pool when a selected provider does not
expose proxy support, rather than silently making an unproxied request. Providers
requiring multiple credentials (e.g. app ID + secret) retain their explicit native
options; they are not mapped to a flat list of API keys. Explicit TranslatePy
custom `request` owns its own proxy configuration; avoid combining it with a
proxy override. Translators' `get_languages()` has no proxy parameter and is not
covered by plugin-level rotation. SDKs may hide network or HTTP status errors;
rotation only occurs when the original exception or cause exposes a recognized
failure. Third-party clients retain their own internal caching and retry behavior.
Hugging Face model/dataset downloading is separate and not covered by this change.

## Tests

Run `python -m unittest discover -v`. The 55 previous tests (two expectations
updated for correct proxy handling) and 11 new failover tests passed. The new
cases use mocked APIs; live keys, live proxies and installed third-party SDKs
were not tested. Existing V10 local-file and loopback HTTP tests remain included.
