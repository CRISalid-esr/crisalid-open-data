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
    # The .invalid domain never resolves: a test cannot reach a real service by mistake
    graphql_url: str = Field(
        default="http://source.invalid/graphql", validation_alias="GRAPHQL_URL"
    )
    store_query_url: str = Field(
        default="http://store.invalid/query", validation_alias="STORE_QUERY_URL"
    )
    store_graph_url: str = Field(
        default="http://store.invalid/store", validation_alias="STORE_GRAPH_URL"
    )
