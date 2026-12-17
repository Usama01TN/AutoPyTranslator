# coding=utf-8
"""
Init providers.
"""
from os.path import dirname, join, exists
from inspect import getmembers, isclass
from importlib import import_module
from pkgutil import iter_modules
from logging import getLogger

# Import the base class for type checking.
try:
    from .translatorplugin import TranslatorPlugin
except:
    from translatorplugin import TranslatorPlugin

# Dictionary to hold all discovered classes: {"ClassName": ClassObject}.
AVAILABLE_PLUGINS = {}
# Plugins that could not be loaded (usually an optional dependency is missing): {"moduleName": "reason"}.
DISCOVERY_ERRORS = {}


def _discoverTransPlugins():
    """
    Dynamically loads all TranslatorPlugin subclasses from api/ and local/ packages.
    """
    for subPkg in ['plugins']:
        packagePath = join(dirname(__file__), subPkg)
        searchPaths = [packagePath]
        if not exists(packagePath):
            # Frozen apps (PyInstaller) and zipped installs have no plugins folder on disk: ask the package.
            try:
                searchPaths = list(import_module('.{}'.format(subPkg), package=__package__).__path__)
            except Exception:
                continue
        # Iterate through all modules inside the subpackage directory.
        for _, moduleName, isPkg in iter_modules(searchPaths):
            if isPkg or moduleName.startswith("_"):
                continue
            fullModuleName = '{}.{}'.format(subPkg, moduleName)
            try:
                # Import the module relative to the root package.
                try:
                    module = import_module('.{}.{}'.format(subPkg, moduleName), package=__package__)
                except Exception as firstError:
                    try:
                        module = import_module(fullModuleName, package=__package__)
                    except Exception:
                        raise firstError  # report the real cause, not the failed fallback
                # Inspect module members for TranslatorPlugin subclasses.
                for name, obj in getmembers(module, isclass):
                    # Check if it inherits from TranslatorPlugin (excluding TranslatorPlugin itself).
                    if issubclass(obj, TranslatorPlugin) and obj is not TranslatorPlugin:
                        # Ensure the class was defined in that module (not imported into it).
                        if obj.__module__ == module.__name__:
                            AVAILABLE_PLUGINS[name] = obj
                            # Expose class at root level.
                            globals()[name] = obj
            except Exception as err:
                DISCOVERY_ERRORS[moduleName] = u'{}: {}'.format(type(err).__name__, err)
                getLogger(u'autopytranslator').debug(u'Could not import {}: {}'.format(fullModuleName, err))


# Run plugin discovery.
_discoverTransPlugins()
# Export discovered plugin classes.
__all__ = list(AVAILABLE_PLUGINS.keys())
