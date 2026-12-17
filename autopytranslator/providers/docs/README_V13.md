# V13 — Ollama official Python SDK

V13 retains the V12 native REST adapter and adds a selectable official SDK backend to `OllamaPlugin`. All other V12 files are unchanged. Install `ollama` in your current Python environment if it is not already installed (`python -m pip install -U ollama`). SDK imports are lazy and REST does not require the SDK. A modern SDK using HTTPX's `proxy` argument is expected; tested HTTPX version: 0.28.1.

```python
from ollamaplugin import OllamaPlugin

plugin = OllamaPlugin(model='qwen2.5:7b', languageSource='en',
                      languageTarget='aeb', extraPrompt='Use natural Tunisian Derja.')
print(plugin.translate('How are you?', backend='sdk', temperature=0.2, timeout=120))
print(plugin.refreshModels(backend='sdk'))
print(plugin.lastError)
```

`backend='rest'` (default) preserves V12. `backend='sdk'` calls the official `ollama.Client.chat()` / `Client.list()` methods. `from ollama import chat` is the same SDK's global-client convenience function; it is intentionally not used internally because it cannot reliably configure each retry's host, key, proxy, and timeout. There is no silent fallback from SDK to REST on errors. Backend selection is per call, not a constructor parameter.

## Cloud and failover

```python
plugin.model = 'YOUR_CLOUD_MODEL_ID'
plugin.apiKeys = ['KEY_1', 'KEY_2']
plugin.proxyList = [
    {'http': 'http://p1:3128', 'https': 'http://p1:1080'},
    {'http': 'http://p2:3128', 'https': 'http://p2:1080'},
]
print(plugin.translate('Hello', backend='sdk', base_url='https://ollama.com/api'))
```

Each attempt creates an independently configured SDK client. The proxy URL is selected from the active complete dictionary using the endpoint scheme; missing scheme entries are rejected (an `all` entry is also accepted). Environment proxies are disabled in SDK mode to honor explicit proxy lists and prevent unintended direct/environment fallback. Authentication is applied according to the shared credential policy; a request hook removes any SDK-injected environment key when none is selected. Redirects are disabled. SDK responses are normalized to dictionaries for the same strict non-streaming completion validation as REST. The shared failover handles recognized authentication errors and proxy/connect timeout errors independently; rate limits, read timeouts, generic connection errors and server failures are not retried. Older SDKs without a public `close()` method use their underlying HTTPX client's close method. No global environment or path modifications.

All dialect IDs, corpus examples, extra prompts, and native generation options from V12 are available unchanged. No model pulls are performed. Remote HTTPS policy remains unchanged.

## Validation

Run `python -m unittest discover -v`. In the build environment: 86 discovered, 85 passed (76 previous + 9 new), 1 skipped (real SDK loopback; official SDK unavailable). The new tests mock the SDK client and use real HTTPX exception and request classes. The optional loopback test exercises official SDK model discovery and translation against a simulated HTTP server when the SDK is installed. Actual local LLM inference and cloud authentication remain unverified.

References: https://github.com/ollama/ollama-python and https://github.com/ollama/ollama-python/blob/main/ollama/_client.py
