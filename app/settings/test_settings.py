from pydantic import Field

from app.settings.app_settings import AppSettings


class TestAppSettings(AppSettings):
    """
    Settings for the test environment, which need no configuration
    """
    __test__ = False

    public_base_iri: str = Field(
        default="https://data.example.org", validation_alias="PUBLIC_BASE_IRI"
    )
