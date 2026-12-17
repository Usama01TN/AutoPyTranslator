# coding=utf-8
"""
Translator Plugin.
"""


class TranslatorPlugin(object):
    """
    TranslatorPlugin class.
    """

    def __init__(self, *args, **kwargs):
        """
        Constructor.
        :param args: Positional arguments.
        :param kwargs: Keyword arguments.
        """
        self.__m_model = kwargs.get(u'model', args[0] if len(args) > 0 else '')  # type: str
        self.__m_models = kwargs.get(u'models', args[1] if len(args) > 1 else [])  # type: list[str]
        self.__m_languages = kwargs.get(u'languages', args[2] if len(args) > 2 else {})  # type: dict[str, list[str]]
        self.__m_languageSource = kwargs.get(u'languageSource', args[3] if len(args) > 3 else '')  # type: str
        self.__m_languageTarget = kwargs.get(u'languageTarget', args[4] if len(args) > 4 else '')  # type: str
        self.__m_text = kwargs.get(u'text', args[5] if len(args) > 5 else '')  # type: str
        self.__m_apiKeys = kwargs.get(u'apiKeys', args[6] if len(args) > 6 else [])  # type: list[str]
        self.__m_proxyList = kwargs.get(u'proxyList', args[7] if len(args) > 7 else [])  # type: list[dict[str, str]]
        self.__m_lastError = kwargs.get(u'lastError', args[8] if len(args) > 8 else '')  # type: str
        self.__m_extraPrompt = (kwargs.get(u'extraPrompt', args[9] if len(args) > 9 else ''))  # type: str

    # Models

    def getModels(self):
        """
        :return: list[str | unicode]
        """
        return self.__m_models

    def setModels(self, models):
        """
        :param models: list[str | unicode]
        :return:
        """
        self.__m_models = models  # type: list[str]

    def getModel(self):
        """
        :return: str | unicode
        """
        return self.__m_model

    def setModel(self, model):
        """
        :param model: str | unicode
        :return:
        """
        self.__m_model = model  # type: str

    # Languages

    def getLanguages(self, model=''):
        """
        :param model: str | unicode
        :return: list[str | unicode] | dict[str | unicode, list[str | unicode]]
        """
        return self.__m_languages.get(model, []) if model else self.__m_languages

    def setLanguages(self, model='', languages=None):
        """
        :param model: str | unicode
        :param languages: list[str | unicode]
        :return:
        """
        self.__m_languages[model] = languages if languages is not None else []  # type: list[str]

    # Translation configuration

    def getLanguageSource(self):
        """
        :return: str | unicode
        """
        return self.__m_languageSource

    def setLanguageSource(self, languageSource):
        """
        :param languageSource: str | unicode
        :return:
        """
        self.__m_languageSource = languageSource  # type: str

    def getLanguageTarget(self):
        """
        :return: str | unicode
        """
        return self.__m_languageTarget

    def setLanguageTarget(self, languageTarget):
        """
        :param languageTarget: str | unicode
        :return:
        """
        self.__m_languageTarget = languageTarget  # type: str

    def getText(self):
        """
        :return: str | unicode
        """
        return self.__m_text

    def setText(self, text):
        """
        :param text: str | unicode
        :return:
        """
        self.__m_text = text  # type: str

    # Extra translation instructions

    def getExtraPrompt(self):
        """
        :return: str | unicode
        """
        return self.__m_extraPrompt

    def setExtraPrompt(self, extraPrompt):
        """
        Set optional translation instructions. None clears the prompt.
        :param extraPrompt: str | unicode | None
        :return:
        """
        self.__m_extraPrompt = extraPrompt  # type: str

    # API keys

    def getApiKeys(self):
        """
        :return: list[str | unicode] | str | unicode
        """
        return self.__m_apiKeys

    def setApiKeys(self, apiKeys):
        """
        :param apiKeys: list[str | unicode] | str | unicode
        :return:
        """
        self.__m_apiKeys = [apiKeys] if hasattr(apiKeys, u'encode') else apiKeys  # type: list[str]

    # Proxy configuration

    def getProxyList(self):
        """
        :return: list[dict[str | unicode, str | unicode]]
        """
        return self.__m_proxyList

    def setProxyList(self, proxyList):
        """
        :param proxyList: list[dict[str | unicode, str | unicode]]
        :return:
        """
        self.__m_proxyList = proxyList  # type: list[dict[str, str]]

    # Error handling

    def getLastError(self):
        """
        :return: str | unicode
        """
        return self.__m_lastError

    def setLastError(self, lastError):
        """
        :param lastError: str | unicode
        :return:
        """
        self.__m_lastError = lastError  # type: str

    # Translation

    def translate(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        :return: str | unicode
        """
        return ''

    # Properties

    model = property(getModel, setModel)
    models = property(getModels, setModels)
    languageSource = property(getLanguageSource, setLanguageSource)
    languageTarget = property(getLanguageTarget, setLanguageTarget)
    text = property(getText, setText)
    apiKeys = property(getApiKeys, setApiKeys)
    proxyList = property(getProxyList, setProxyList)
    lastError = property(getLastError, setLastError)
    extraPrompt = property(getExtraPrompt, setExtraPrompt)
