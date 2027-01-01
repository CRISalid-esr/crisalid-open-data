"""
Loading of the effective rules, at startup.
"""
import importlib
from pathlib import Path
from typing import Dict, Optional

import yaml
from loguru import logger

from app.rules.defaults import people, structures
from app.rules.registry import Origin, RuleRegistry, RulesError, RuleSet
from app.settings.app_settings import AppSettings

_WORDINGS_FILE = Path(__file__).with_name("wordings.fr.yaml")


def load_rules(settings: AppSettings) -> RuleSet:
    """
    Load the default rules, then the institution module if there is one

    :param settings: application settings
    :return: the effective rules
    :raises RulesError: if the institution module is invalid
    """
    registry = RuleRegistry()
    if settings.rules_use_defaults:
        register_defaults(registry)
    else:
        logger.warning("Default rules are discarded")
    registry.close_defaults()
    if settings.rules_module:
        _register_institution_module(registry, settings.rules_module)
    rule_set = registry.build()
    for rule in rule_set.rules:
        if rule.origin in (Origin.REPLACED, Origin.DISABLED):
            logger.warning("Default condition {}: {}", rule.identifier, rule.origin.value)
    for entity_type in registry.overridden_views:
        logger.warning("Public view of {}: given by the institution module", entity_type)
    return rule_set


def register_defaults(registry: RuleRegistry) -> None:
    """
    Register the default conditions and public views

    :param registry: the registry to fill
    """
    wordings = _load_wordings()
    structures.register(registry, wordings)
    people.register(registry, wordings)


def _load_wordings() -> Dict[str, str]:
    return yaml.safe_load(_WORDINGS_FILE.read_text(encoding="utf-8"))


def _register_institution_module(registry: RuleRegistry, module_name: str) -> None:
    try:
        module = importlib.import_module(module_name)
    except Exception as error:
        raise RulesError(f"Cannot import the rules module {module_name}: {error}") from error
    register: Optional[object] = getattr(module, "register", None)
    if not callable(register):
        raise RulesError(f"The rules module {module_name} has no register(registry) function")
    try:
        register(registry)
    except RulesError:
        raise
    except Exception as error:
        raise RulesError(f"The rules module {module_name} failed: {error}") from error
