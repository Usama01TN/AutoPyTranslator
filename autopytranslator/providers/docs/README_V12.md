# V12 — OllamaPlugin

Adds `../plugins/ollamaplugin.py` and `test_ollama_plugin.py` to V11. All original V11
files are byte-for-byte unchanged. No additional Python dependencies beyond
`requests`. No pathlib, no sys.path changes, no backend-specific constructor
configuration.

## Local server

Install Ollama using its official instructions (https://ollama.com/download).
Start `ollama serve` if the server is not already running, and obtain a model
with `ollama pull <model>` if necessary. These are manual operations; the plugin
never downloads models, starts processes, or selects a model for you.

```python
from ollamaplugin import OllamaPlugin

plugin = OllamaPlugin(
    model='qwen2.5:7b',  # Example: must already be installed on your server.
    languageSource='en', languageTarget='aeb',
    extraPrompt='Use natural everyday Tunisian Derja.',
)
print(plugin.refreshModels())
print(plugin.translate('What are you doing today?', temperature=0.2,
                       num_predict=256, timeout=120))
print(plugin.lastError)
```

`base_url` defaults to `http://localhost:11434/api`. The server root and `/api`
root are both accepted. It is passed on each operation, not stored at init.
As in V11, remote servers must use HTTPS; plain HTTP is allowed on loopback
only. Remote HTTPS reverse proxies must expose the native `/api` routes at the
root. Normal requests environment proxy behavior still applies.

## Cloud and failover

```python
plugin.model = 'YOUR_CLOUD_MODEL_ID'
plugin.apiKeys = ['KEY_1', 'KEY_2']
plugin.proxyList = [
    {'http': 'http://10.10.1.10:3128', 'https': 'http://10.10.1.10:1080'},
    {'http': 'http://20.20.1.10:3128', 'https': 'http://20.20.1.10:1080'},
]
print(plugin.translate('Hello', 'en', 'aeb', base_url='https://ollama.com/api'))
```

Direct cloud requests require a bearer key. Stored `apiKeys`, explicit
`api_key` overrides and `OLLAMA_API_KEY` (official cloud only) are supported.
Local Ollama needs no API key; explicit or stored keys are sent if supplied,
for authenticated gateways. Do not reuse unrelated credentials when changing
servers. Use `api_key=[]` to explicitly disable configured keys for local
operations. Cloud environment keys are not forwarded to local/custom hosts.
Proxy configuration uses the existing V11 independent bounded failover for
both translation and model discovery. See README_V11.md for exact retry policy.
429, 5xx, TLS and ambiguous read/connection errors stop rather than bypass
limits or retry a potentially charged request. No silent direct fallback.

## Native options

```python
plugin.translate('Hello', 'en', 'aeb-Latn',
                 options={'temperature': 0.1, 'num_ctx': 4096, 'num_predict': 256},
                 keep_alive='5m', timeout=120)
```

Native runtime options can be supplied inside `options`, or common ones such
as `temperature`, `top_p`, `top_k`, `num_ctx`, `num_predict`, `seed`, `stop`
can be supplied directly. `max_tokens` and `max_output_tokens` are aliases for
`num_predict` (do not combine limits). `think` and `keep_alive` are optional
native top-level parameters; support varies by model/server. Reasoning from
`message.thinking` is ignored. A completed plain-text response is required;
truncation, tool calls, streaming, and structured output are not supported.
No default temperature, token limit, or thinking mode is imposed.

All existing shared 62 Arabic dialect/script choices, extraPrompt overrides,
and optional corpus assistance (`corpus`, `corpusExamples`, `corpusMinScore`)
are supported. Model catalog discovery via `GET /api/tags` lists advertised
model names (including models that may not support chat). It does not verify
translation capabilities or automatically select a model. The target dialect
quality is model-dependent.

## References and validation

- https://docs.ollama.com/api/chat
- https://docs.ollama.com/api/tags
- https://docs.ollama.com/api/authentication

Run `python -m unittest discover -v`. 76 tests passed: the original 66 plus 10
Ollama tests, including mocked failover, native payload checks, dialect/corpus
prompt handling, response validation and real HTTP transport to a local test
server. No actual Ollama model inference, cloud authentication or external
proxy connection was tested.
