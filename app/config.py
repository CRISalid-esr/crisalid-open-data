"""
Settings loading module
"""
import os
from functools import lru_cache
from typing import Dict, Type

from app.settings.app_env_types import AppEnvTypes
from app.settings.app_settings import AppSettings
from app.settings.development_settings import DevAppSettings
from app.settings.production_settings import ProdAppSettings
from app.settings.test_settings import TestAppSettings

ENVIRONMENTS: Dict[AppEnvTypes, Type[AppSettings]] = {
    AppEnvTypes.PROD: ProdAppSettings,
    AppEnvTypes.DEV: DevAppSettings,
    AppEnvTypes.TEST: TestAppSettings,
}


@lru_cache()
def get_app_settings() -> AppSettings:
    """
    Main entry point for settings loading

    :return: settings of the environment named by APP_ENV, production by default
    """
    app_env = AppEnvTypes(os.environ.get("APP_ENV", AppEnvTypes.PROD.value))
    return ENVIRONMENTS[app_env]()
