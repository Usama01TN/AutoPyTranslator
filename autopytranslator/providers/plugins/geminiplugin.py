# coding=utf-8
"""
Google Gemini Developer API translation plugin.
"""
from os.path import dirname
from sys import path

try:
    from urllib.parse import quote
except:
    from urllib import quote

if dirname(__file__) not in path:
    path.append(dirname(__file__))
if dirname(dirname(__file__)) not in path:
    path.append(dirname(dirname(__file__)))

try:
    from ._llmapi import APIError, options_for, translation_input, connection, request_json, set_error, require_text, \
        llm_languages, extra_prompt_for
    from ..translatorplugin import TranslatorPlugin
except:
    from _llmapi import APIError, options_for, translation_input, connection, request_json, set_error, require_text, \
        llm_languages, extra_prompt_for
    from translatorplugin import TranslatorPlugin


class GeminiPlugin(TranslatorPlugin):
    """
    Use the installed requests library and Gemini's native REST API.
    """
    _BASE_URL = 'https://generativelanguage.googleapis.com/v1beta'
    _ENV_KEYS = (u'GEMINI_API_KEY', u'GOOGLE_API_KEY')

    def getLanguages(self, model=''):
        """
        Include regional Arabic dialects in the model's prompt-supported language choices.
        """
        return llm_languages(self, super(GeminiPlugin, self).getLanguages(), model)

    def translate(self, *args, **kwargs):
        """
        Translate text, source, target; native REST options are keyword arguments.
        :param args: any
        :param kwargs: any
        :return: str | unicode
        """
        self.lastError = ''
        try:
            options = options_for(self, args, kwargs)
            instruction = translation_input(self, extra_prompt_for(self, options))
            if instruction is None:
                return self.text
            url, key, transport = connection(self, options, self._BASE_URL, self._ENV_KEYS)
            headers = {'x-goog-api-key': key, u'Content-Type': 'application/json'}
            model = self.model[7:] if self.model.startswith(u'models/') else self.model
            if not model or '/' in model:
                raise APIError(u'Use a Gemini model ID or models/<model-id>.')
            if 'generationConfig' in options and 'generation_config' in options:
                raise APIError(u'Use only one generation configuration argument.')
            config = options.pop(u'generationConfig', options.pop(u'generation_config', {}))
            if not isinstance(config, dict):
                raise APIError(u'generationConfig must be a dictionary.')
            config = dict(config)
            for name, native in ((u'temperature', u'temperature'), (u'top_p', u'topP'), (u'top_k', u'topK'),
                                 (u'max_output_tokens', u'maxOutputTokens'), (u'stop_sequences', u'stopSequences')):
                if name in options:
                    config[native] = options.pop(name)
            if config.get(u'candidateCount', config.get(u'candidate_count', 1)) != 1:
                raise APIError(u'translate() requires a single candidate.')
            if config.get(u'responseMimeType', config.get(u'response_mime_type', u'text/plain')) != 'text/plain' or any(
                    k in config for k in (
                            u'responseSchema', u'responseJsonSchema', u'response_schema', u'response_json_schema',
                            u'responseModalities', u'response_modalities')):
                raise APIError(u'translate() requires plain-text output.')
            if set(options).intersection((
                    u'contents', u'systemInstruction', u'system_instruction', u'tools', u'toolConfig', u'tool_config',
                    u'cachedContent', u'cached_content', u'stream')):
                raise APIError(u'Conflicting or non-text Gemini options are not supported.')
            body = dict(options)
            body.update(contents=[{'role': 'user', u'parts': [{'text': self.text}]}],
                        systemInstruction={'parts': [{'text': instruction}]})
            if config:
                body['generationConfig'] = config
            data = request_json(
                u'POST', url + '/models/' + quote(model, safe='') + ':generateContent', headers, transport, json=body)
            if (data.get(u'promptFeedback') or {}).get(u'blockReason'):
                raise APIError(u'Gemini blocked the prompt.')
            candidates = data.get(u'candidates')
            if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
                raise APIError(u'Gemini returned no candidates.')
            candidate = candidates[0]
            if candidate.get(u'finishReason') not in (None, u'STOP'):
                raise APIError(u'Gemini candidate did not finish normally (truncated, filtered or non-text).')
            parts = (candidate.get(u'content') or {}).get(u'parts', [])
            return require_text(u''.join(part['text'] for part in parts if isinstance(part, dict) and not part.get(
                u'thought') and hasattr(part.get(u'text'), 'encode')))
        except Exception as exc:
            set_error(self, exc)
            return ''

    def refreshModels(self, **kwargs):
        """
        List models supporting generateContent, including paginated results.
        """
        self.lastError = ''
        try:
            options = dict(kwargs)
            url, key, transport = connection(self, options, self._BASE_URL, self._ENV_KEYS)
            page_size = options.pop(u'page_size', 100)
            if options:
                raise APIError(u'Unsupported model discovery options.')
            headers = {'x-goog-api-key': key, u'Accept': 'application/json'}
            models, seen = [], set()
            params = {'pageSize': page_size}
            while True:
                data = request_json(u'GET', url + '/models', headers, transport, params=dict(params))
                items = data.get(u'models', [])
                if not isinstance(items, list):
                    raise APIError(u'Gemini returned an invalid model catalog.')
                for item in items:
                    if isinstance(item, dict) and 'generateContent' in item.get(
                            u'supportedGenerationMethods', []) and hasattr(item.get(u'name'), 'encode'):
                        name = item['name']
                        name = name[7:] if name.startswith(u'models/') else name
                        if name not in models:
                            models.append(name)
                token = data.get(u'nextPageToken')
                if not token:
                    break
                if token in seen:
                    raise APIError(u'Gemini returned a repeated page token.')
                seen.add(token)
                params['pageToken'] = token
            self.models = models
            return models
        except Exception as exc:
            set_error(self, exc)
            return []
