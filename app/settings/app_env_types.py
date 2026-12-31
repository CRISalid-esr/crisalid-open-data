from enum import Enum


class AppEnvTypes(Enum):
    """
    Application environments, selected by the APP_ENV environment variable
    """
    PROD = "PROD"
    DEV = "DEV"
    TEST = "TEST"
