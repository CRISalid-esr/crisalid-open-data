from typing import NamedTuple


class EntityKey(NamedTuple):
    """
    Identifies an entity inside the service: two entities of different types may have the
    same `uid`. Never public, unlike `EntityRef`.
    """
    entity_type: str
    uid: str
