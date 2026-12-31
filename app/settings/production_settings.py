from app.settings.app_settings import AppSettings


class ProdAppSettings(AppSettings):
    """
    Settings for the production environment, read from environment variables only
    """
