# coding=utf-8
"""
Bounded, independent credential and proxy failover. No global mutation.
"""
from requests.exceptions import SSLError, ProxyError, ConnectTimeout
from os import environ

try:
    from urllib.parse import urlsplit, unquote
except ImportError:  # Python 2
    from urlparse import urlsplit
    from urllib import unquote


class FailoverError(Exception):
    """
    Credential-safe exhaustion message.
    """


class HTTPFailure(FailoverError):
    """
    HTTPFailure class.
    """

    def __init__(self, status, retry_after=None):
        self.status = status
        self.retry_after = retry_after
        super(HTTPFailure, self).__init__(u'API returned HTTP {}.'.format(status))


def key_pool(configured, explicit=None, env_names=()):
    values = explicit if explicit is not None else configured
    if hasattr(values, 'encode'):
        values = [values]
    if values is None:
        values = []
    if not isinstance(values, (list, tuple)):
        raise ValueError(u'apiKeys must be a list of strings.')
    result = []
    for key in values:
        if not hasattr(key, 'encode') or '\r' in key or '\n' in key:
            raise ValueError(u'Invalid API key.')
        if key.strip() and key not in result:
            result.append(key)
    if not result and explicit is None:
        for name in env_names:
            key = environ.get(name)
            if key and '\r' not in key and '\n' not in key and key not in result:
                result.append(key)
    return result or [None]


def proxy_pool(configured, explicit=None):
    values = explicit if explicit is not None else configured
    if isinstance(values, dict):
        values = [values]
    if values is None:
        values = []
    if not isinstance(values, (list, tuple)):
        raise ValueError(u'proxyList must be a list of proxy dictionaries.')
    result = []
    for proxy in values:
        if not isinstance(proxy, dict) or any(
                not hasattr(k, 'encode') or not hasattr(v, 'encode') or not v.strip() for k, v in proxy.items()):
            raise ValueError(u'Each proxy must be a dictionary of URL strings.')
        if proxy not in result:
            result.append(dict(proxy))
    return result or [None]


def _status_kind(status):
    # 429 is a rate limit, not an invitation to evade a provider quota.
    if status in (401, 402, 403):
        return 'key'
    if status == 407:
        return 'proxy'
    return None


def failure_kind(exc):
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, HTTPFailure):
            return _status_kind(exc.status)
        if isinstance(exc, SSLError):
            return None
        if isinstance(exc, (ProxyError, ConnectTimeout)):
            return 'proxy'
        # A read timeout or generic connection reset may follow a paid request.
        # Do not resend automatically when delivery is ambiguous.
        response = getattr(exc, u'response', None)
        status = getattr(response, u'status_code', None)
        if isinstance(status, int):
            return _status_kind(status)
        status = getattr(exc, u'status_code', None)
        if isinstance(status, int):
            return _status_kind(status)
        if type(exc).__module__.startswith(
                u'deep_translator.') and type(exc).__name__ in (u'AuthorizationException', u'ApiKeyException'):
            return 'key'
        exc = getattr(exc, u'__cause__', None) or getattr(exc, u'__context__', None)  # absent on Python 2
    return None


class Failover:
    """
    Each failure advances exactly one axis; no cycles, no silent direct fallback.
    """

    def __init__(self, keys, proxies):
        self.keys = keys
        self.proxies = proxies
        self.key_index = 0
        self.proxy_index = 0

    @property
    def key(self):
        return self.keys[self.key_index]

    @property
    def proxy(self):
        value = self.proxies[self.proxy_index]
        return dict(value) if value is not None else None

    def run(self, operation):
        attempts = 0
        while True:
            attempts += 1
            try:
                return operation(self.key, self.proxy)
            except Exception as exc:
                kind = failure_kind(exc)
                if kind == 'key' and self.key_index + 1 < len(self.keys):
                    self.key_index += 1
                elif kind == 'proxy' and self.proxy_index + 1 < len(self.proxies):
                    self.proxy_index += 1
                elif kind:
                    if attempts == 1 and len(self.keys) == len(self.proxies) == 1:
                        raise
                    raise FailoverError(
                        u'{} failover exhausted after {} attempt(s).'.format(
                            u'API key' if kind == 'key' else 'Proxy', attempts))
                else:
                    raise


def redact(message, keys=(), proxies=()):
    secrets = list(keys or [])
    for proxy in proxies or []:
        if not proxy:
            continue
        for value in proxy.values():
            secrets.append(value)
            try:
                parsed = urlsplit(value)
                if parsed.username:
                    secrets.extend((parsed.username, unquote(parsed.username)))
                if parsed.password:
                    secrets.extend((parsed.password, unquote(parsed.password)))
            except ValueError:
                pass
    for secret in sorted({s for s in secrets if hasattr(s, 'encode') and s}, key=len, reverse=True):
        message = message.replace(secret, u'[redacted]')
    return message
