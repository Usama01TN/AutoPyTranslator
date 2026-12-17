# Translation plugins V5

Drop the three new `*plugin.py` files alongside the existing `../translatorplugin.py`.
The full ZIP also includes all V4 files unchanged. Module names intentionally differ
from third-party package names to avoid import shadowing.

Optional dependencies (install only if absent, using your existing environment):

    python -m pip install translators translatepy translatorai

No plugin installs packages, modifies sys.path, or uses pathlib. Third-party
libraries are imported lazily. Backend configuration belongs to translate(), not
plugin construction. The shared translate(text, source, target) positional form
and text/languageSource/languageTarget/model keyword overrides update the plugin
properties. Blank strings and same-language requests return unchanged. Missing
source defaults to auto; missing target is an error. Failures return '' and set
lastError. Successful calls clear lastError.

## TranslatorsPlugin

    from translatorsplugin import TranslatorsPlugin
    p = TranslatorsPlugin(model='google', languageSource='en', languageTarget='fr', text='Hello')
    print(p.translate(timeout=10, sleep_seconds=0))
    print(p.refreshModels())
    print(p.refreshLanguages())

Default provider: bing. refreshModels reads the installed package's translators_pool;
refreshLanguages uses get_languages and may perform a provider request. It records
source codes rather than claiming every language pair is supported. Provider IDs are
matched case-insensitively against the installed pool. Native translate_text kwargs
can be passed directly or in translateKwargs. The first configured proxyList entry
is used unless proxies is explicitly supplied. Async and detailed/dictionary result
modes are rejected to preserve the synchronous string-return interface. Default
translation timeout is 30 seconds; native library controls how it applies this.

## TranslatePyPlugin

    from translatepyplugin import TranslatePyPlugin
    p = TranslatePyPlugin(model='google', languageSource='en', languageTarget='fr', text='Hello')
    print(p.translate(service_url='translate.google.com'))
    print(p.translate(model='auto'))

Default: google. model='auto' invokes the library's aggregate Translator; it can
contact multiple services. To restrict it, use services_list with the aggregate
constructor, or select a single provider. The upstream package is translatepy,
not the unrelated PyPI package translate. Provider constructor options belong in
translate(), either as direct kwargs or translatorKwargs; translatorArgs are
native positional constructor arguments. translateKwargs are method arguments;
the verified upstream translate method has only text, destination and source.
The first three arguments are supplied from plugin state. refreshModels checks
available exports; refreshLanguages reads the provider's static private language
list if available, which is version-dependent and may not reflect live availability.
It returns an error rather than inventing codes for providers lacking this list.
For proxies, pass a custom native request object or configure proxyList with the
same URL in each entry's http and https fields. Native service instances supplied
in services_list control their own request objects. The upstream library does not
provide a uniform per-call timeout or API-key option. Review its README disclaimer
before commercial use.

## TranslatorAIPlugin

    from translatoraiplugin import TranslatorAIPlugin
    p = TranslatorAIPlugin(model='modern_mt', languageSource='en', languageTarget='fr', text='Hello')
    print(p.translate())
    print(p.detect('Bonjour'))

Default: google. Providers: google, deepl, amazon, modern_mt, libre. This library
calls the remote aitranslator.com service, not the corresponding official provider
SDKs or your local LibreTranslate instance. It exposes no extra constructor or
translation options (including timeout, API key, or per-client proxies) in the
verified public API; the wrapper rejects unsupported explicit options and proxyList
rather than pretending to apply them. Inherited apiKeys are not sent by any of the
three new adapters. No language listing API is documented; setLanguages(model, codes)
can supply your own verified list. detect uses the upstream first-100-character limit.

All three new adapters may send text to third-party servers; do not use them for
sensitive text without understanding the provider's data handling. Provider
availability, rate limits, network configuration and credentials are not validated
by mock tests.

## Tests

    python -m unittest discover -v

13 mock tests (8 new + 5 unchanged V4) passed in the creation environment. The
actual three new libraries were not installed; no live provider calls were made.
The existing CTranslate2/Argos runtime inference is not covered by these tests.

## Upstream API references

- https://github.com/UlionTse/translators
- https://github.com/Animenosekai/translate
- https://pypi.org/project/translatorai/
- https://github.com/RedPiarOfficial/AiTranslator/blob/main/Translator/client.py
