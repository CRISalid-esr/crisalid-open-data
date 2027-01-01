"""Tries to publish all the names of a person"""
from app.models.public.person import PublicPerson
from app.rules.defaults.people import person_view


def register(registry):
    """Register the overrides"""
    @registry.view("person")
    def _view(person):
        fields = person_view(person).model_dump()
        return PublicPerson.model_validate(fields | {"name_variants": person.names})
