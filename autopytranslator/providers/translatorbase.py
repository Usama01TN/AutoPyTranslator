# coding=utf-8
"""
Translator base.
"""
from importlib import import_module


def _providersModule():
    """
    The providers package, whether imported as a package or as top level modules.
    """
    package = __name__.rpartition('.')[0]
    return import_module(package) if package else import_module('__init__')


class TranslatorBase(object):
    """
    TranslatorBase class.
    """

    def __init__(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        """
        requests = dict(kwargs)
        for p in args:
            requests.update(p)
        self.__m_requests = requests

    @staticmethod
    def providers():
        """
        :return: list[str | unicode]
        """
        return getattr(_providersModule(), '__all__')

    @staticmethod
    def createObject(className, **kwargs):
        """
        :param className: str | unicode
        :param kwargs: any
        :return: TranslatorPlugin
        """
        cls = getattr(_providersModule(), className)
        return cls(**kwargs)

    def parse(self, *args, **kwargs):
        """
        :param args: any
        :param kwargs: any
        :return: str | unicode
        """
        requests = dict(kwargs)
        for p in args:
            requests.update(p)
        if not requests:
            requests = self.__m_requests
        for x in requests:
            for a in requests[x]:
                obj = TranslatorBase.createObject(x, **a)
                result = obj.translate()  # plugins translate(); there is no parse()
                if not obj.getLastError():
                    return result
        emptyObj = TranslatorBase.createObject('TranslatorPlugin')
        return emptyObj.translate()
