# Translation Plugins V14

Production plugin modules and shared helpers use explicit `from package import symbol`
imports. Optional SDK imports remain lazy; multi-provider engines import only the selected
provider class. No wildcard imports, pathlib, or sys.path changes. Existing tests retain
their conventional module imports for mocking. The missing-dependency test now masks
submodules as well as their parent, accurately simulating absence for direct submodule imports.

## Ollama modes

```python
from ollamaplugin import OllamaPlugin

plugin = OllamaPlugin(model='qwen2.5:7b', languageSource='en', languageTarget='aeb')
print(plugin.translate('Hello!', backend='chat'))
print(plugin.refreshModels(backend='chat'))
```

- `chat`: directly imports `from ollama import chat` and calls `chat(**body)`;
  model discovery uses `from ollama import list as list_models`. This uses the SDK's
  shared default client, including its environment configuration (e.g. OLLAMA_HOST).
  No direct `requests` calls. No custom transport overrides or plugin credential/proxy
  lists are accepted in this mode. The SDK itself still communicates over HTTP.
- `sdk`: scoped `ollama.Client` for custom hosts, timeouts, credentials and proxy failover.
- `rest`: existing REST backend; remains default for V13 compatibility.

All modes share prompt generation and validation, including Arabic dialects, corpus examples
and extraPrompt. Install the official `ollama` SDK in the existing environment for SDK modes.

## Tests

`python -m unittest discover -v`: 89 discovered, 88 passed, one skipped (real Ollama SDK
unavailable). New direct-chat tests use a mocked SDK. No live model inference was verified.
Production import style is checked using the Python AST. No new dependencies for REST mode.
