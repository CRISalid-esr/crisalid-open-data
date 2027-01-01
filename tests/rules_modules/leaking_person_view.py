"""Tries to publish the internal identifiers of people, bypassing validation"""
from app.rules.defaults.people import person_view


def register(registry):
    """Register the overrides"""
    @registry.view("person")
    def _view(person):
        identifiers = [item.model_dump() for item in person.identifiers]
        return person_view(person).model_copy(update={"identifiers": identifiers})
