from pydantic_settings import SettingsConfigDict

from app.settings.app_settings import AppSettings


class DevAppSettings(AppSettings):
    """
    Settings for the development environment, also read from a local .env file
    """
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
