# coding=utf-8
"""
Ollama translation plugin with native REST and official Python SDK backends.
"""
from requests.exceptions import ProxyError, ConnectTimeout
from os.path import dirname
from sys import path

try:
    from urllib.parse import urlsplit
except ImportError:  # Python 2
    from urlparse import urlsplit

try:
    from httpx import ProxyError as SDKProxyError, ConnectTimeout as SDKConnectTimeout
    from ollama import Client, ResponseError
except ImportError:  # The SDK is optional: the default REST backend does not need it.
    Client = None


    class SDKProxyError(Exception):
        """
        SDKProxyError class.
        """


    class SDKConnectTimeout(Exception):
        """
        SDKConnectTimeout class.
        """


    class ResponseError(Exception):
        """
        ResponseError class.
        """

if dirname(__file__) not in path:
    path.append(dirname(__file__))
if dirname(dirname(__file__)) not in path:
    path.append(dirname(dirname(__file__)))

try:
    from ._llmapi import APIError, options_for, translation_input, extra_prompt_for, llm_languages, connection, \
        set_error, request_json, require_text
    from ..translatorplugin import TranslatorPlugin
    from ._failover import HTTPFailure
except:
    from _llmapi import APIError, options_for, translation_input, extra_prompt_for, llm_languages, connection, \
        set_error, request_json, require_text
    from translatorplugin import TranslatorPlugin
    from _failover import HTTPFailure


class OllamaPlugin(TranslatorPlugin):
    """
    Translate through Ollama's non-streaming /api/chat endpoint.
    """
    _BASE_URL = 'http://localhost:11434/api'
    _CLOUD_URL = 'https://ollama.com/api'
    _ENV_KEYS = (u'OLLAMA_API_KEY',)
    _RUNTIME_OPTIONS = frozenset((
        'temperature', u'top_p', u'top_k', u'min_p', u'seed', u'num_predict',
        'num_ctx', u'num_batch', u'num_gpu', u'main_gpu', u'num_thread',
        'repeat_penalty', u'repeat_last_n', u'stop', u'presence_penalty',
        'frequency_penalty', u'mirostat', u'mirostat_eta', u'mirostat_tau', 'use_mmap', u'num_keep',
    ))

    def getLanguages(self, model=''):
        """
        Include the shared LLM dialect and script choices.
        """
        return llm_languages(self, super(OllamaPlugin, self).getLanguages(), model)

    def _connection(self, options):
        # Accept a server root or native API root, never the /v1 compatibility API.
        url = options.pop(u'base_url', self._BASE_URL)
        if not hasattr(url, 'encode'):
            raise APIError(u'Base_url must be a URL string.')
        url = url.rstrip(u'/')
        parsed = urlsplit(url)
        if parsed.query or parsed.fragment:
            raise APIError(u'Invalid Ollama API base URL.')
        if parsed.path not in (u'', u'/api'):
            raise APIError(u'Use the Ollama server root or its /api URL.')
        if not url.endswith(u'/api'):
            url += '/api'
        # Do not forward an environment cloud credential to a local/custom server.
        is_cloud = url == self._CLOUD_URL
        options['base_url'] = url
        options.setdefault(u'timeout', 120)
        url, key, transport = connection(
            self, options, self._BASE_URL, self._ENV_KEYS if is_cloud else (),
            key_required=is_cloud, allow_custom=True)
        headers = {'Accept': 'application/json', u'Content-Type': 'application/json'}
        if key:
            headers['Authorization'] = 'Bearer ' + key
        return url, headers, transport

    @staticmethod
    def _backend(options):
        backend = options.pop(u'backend', u'rest')
        if backend not in (u'rest', u'sdk', u'chat'):
            raise APIError(u'Ollama backend must be rest, sdk or chat.')
        return backend

    @staticmethod
    def _directRequest(body=None):
        """
        Use the SDK's default client and its native environment settings.
        """
        try:
            if body is None:
                from ollama import list as list_models
                result = list_models()
            else:
                from ollama import chat
                result = chat(**body)
        except ImportError:
            raise APIError(u'Ollama SDK is unavailable. Install ollama in your current environment.')
        data = result if isinstance(result, dict) else result.model_dump()
        if not isinstance(data, dict) or data.get(u'error'):
            raise APIError(u'Ollama SDK returned an unexpected response.')
        return data

    def _directOptions(self, options):
        if self.apiKeys or self.proxyList or any(
                name in options for name in (u'base_url', u'api_key', u'proxies', u'timeout')):
            raise APIError(u'Use backend="sdk" for custom hosts, keys, proxies or timeouts.')

    @staticmethod
    def _sdkRequest(url, headers, transport, body=None):
        """
        Use a scoped SDK client for every failover attempt, not its global client.
        """
        state = transport['_failover']
        host = url[:-4]  # SDK appends /api/chat and /api/tags itself.
        scheme = urlsplit(host).scheme

        def send(key, proxy):
            request_headers = dict(headers)
            request_headers.pop(u'Authorization', None)
            if key:
                request_headers['Authorization'] = 'Bearer ' + key

            def applyAuth(request):
                # Some SDK versions inject OLLAMA_API_KEY for every host. Enforce
                # the shared helper's explicit credential selection before sending.
                if key:
                    request.headers['Authorization'] = 'Bearer ' + key
                else:
                    request.headers.pop(u'Authorization', None)

            clientOptions = {
                'host': host, u'headers': request_headers,
                'timeout': transport['timeout'], u'follow_redirects': False,
                'trust_env': False, u'event_hooks': {'request': [applyAuth]},
            }
            if proxy:
                selected = proxy.get(scheme) or proxy.get(scheme + '://') or proxy.get(u'all') or proxy.get(u'all://')
                if not selected:
                    raise APIError(u'Proxy dictionary has no entry for the Ollama endpoint scheme.')
                # One fixed endpoint, no redirects: select its exact scheme from
                # the complete dictionary, without conflating HTTP and HTTPS ports.
                clientOptions['proxy'] = selected
            if Client is None:
                raise APIError(u'Ollama SDK is unavailable. Install ollama in your current environment.')
            client = None
            try:
                client = Client(**clientOptions)
                result = client.chat(**body) if body is not None else client.list()
                data = result if isinstance(result, dict) else result.model_dump()
                if not isinstance(data, dict):
                    raise APIError(u'Ollama SDK returned an unexpected response.')
                if data.get(u'error'):
                    raise APIError(u'Ollama SDK reported an error in its response.')
                return data
            except ResponseError as exc:
                status = getattr(exc, u'status_code', None)
                if isinstance(status, int) and status >= 100:
                    raise HTTPFailure(status)
                raise APIError(u'Ollama SDK reported an error.')
            except SDKProxyError:
                raise ProxyError(u'Ollama SDK proxy failure.')
            except SDKConnectTimeout:
                raise ConnectTimeout(u'Ollama SDK connection timeout.')
            finally:
                if client is not None:
                    close = getattr(client, u'close', None)
                    if not callable(close):
                        # Older SDK versions have no public close method.
                        close = getattr(getattr(client, u'_client', None), u'close', None)
                    if callable(close):
                        close()

        return state.run(send)

    def translate(self, *args, **kwargs):
        """
        Translate text, source, target with optional native Ollama generation settings.
        :param args: any
        :param kwargs: any
        :return: str | unicode
        """
        self.lastError = ''
        url = headers = transport = ''
        try:
            options = options_for(self, args, kwargs)
            instruction = translation_input(self, extra_prompt_for(self, options))
            if instruction is None:
                return self.text
            backend = self._backend(options)
            if backend == 'chat':
                self._directOptions(options)
            else:
                url, headers, transport = self._connection(options)
            if options.pop(u'stream', False) is not False:
                raise APIError(u'translate() requires a non-streaming response.')
            config = options.pop(u'options', {})
            if not isinstance(config, dict):
                raise APIError(u'Ollama options must be a dictionary.')
            config = dict(config)
            for name in self._RUNTIME_OPTIONS:
                if name in options:
                    config[name] = options.pop(name)
            for alias in (u'max_tokens', u'max_output_tokens'):
                if alias in options:
                    if 'num_predict' in config:
                        raise APIError(u'Use only one output token limit.')
                    config['num_predict'] = options.pop(alias)
            body = {'model': self.model, u'stream': False, u'messages': [
                {'role': 'system', u'content': instruction}, {'role': 'user', u'content': self.text}
            ]}
            if config:
                body['options'] = config
            for name in (u'keep_alive', u'think'):
                if name in options:
                    body[name] = options.pop(name)
            if options:
                raise APIError(
                    u'Unsupported Ollama translation options. Use options for runtime settings; '
                    u'tools and structured output are not supported.')
            if backend == 'chat':
                data = self._directRequest(body)
            elif backend == 'sdk':
                data = self._sdkRequest(url, headers, transport, body)
            else:
                data = request_json(u'POST', url + '/chat', headers, transport, json=body)
            if data.get(u'done') is not True or data.get(u'done_reason') not in (None, u'stop'):
                raise APIError(u'Ollama did not finish normally (incomplete or truncated translation).')
            message = data.get(u'message')
            if not isinstance(message, dict) or message.get(
                    u'tool_calls') or message.get(u'role', u'assistant') != 'assistant':
                raise APIError(u'Ollama returned a non-text completion.')
            # Native reasoning is a separate message.thinking field; never return it.
            return require_text(message.get(u'content'))
        except Exception as exc:
            set_error(self, exc)
            return ''

    def refreshModels(self, **kwargs):
        """
        List models advertised by the chosen Ollama server; do not pull models.
        """
        self.lastError = ''
        url = headers = transport = ''
        try:
            options = dict(kwargs)
            backend = self._backend(options)
            if backend == 'chat':
                self._directOptions(options)
            else:
                url, headers, transport = self._connection(options)
            if options:
                raise APIError(u'Unsupported model discovery options.')
            if backend == 'chat':
                data = self._directRequest()
            elif backend == 'sdk':
                data = self._sdkRequest(url, headers, transport)
            else:
                data = request_json(u'GET', url + '/tags', headers, transport)
            items = data.get(u'models')
            if not isinstance(items, list):
                raise APIError(u'Ollama returned an invalid model catalog.')
            models = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                name = item.get(u'model') or item.get(u'name')
                if hasattr(name, 'encode') and name.strip() and name not in models:
                    models.append(name)
            self.models = models
            return models
        except Exception as exc:
            set_error(self, exc)
            return []
