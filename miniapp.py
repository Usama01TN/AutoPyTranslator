# coding=utf-8
from autopytranslator import AutoTranslate

if __name__ == '__main__':
    trans = AutoTranslate()  # type: AutoTranslate
    trans.update()
    trans.createJsonFile = False
    trans.translateTo = 'ga'
    trans.setProperty(u'selectedLanguage', trans.translateTo)
    print(trans.currentLanguage())
    print(trans.defaultLanguage())
    print(trans.definedLanguages())
    print(trans.translate("Welcome to my program"))
    print(trans.translate("This is an automatic text translator"))
    print(trans.translate("Good luck and God bless you"))
