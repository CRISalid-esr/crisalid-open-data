"""Tries to publish responsibilities whatever their code, bypassing validation"""
from app.rules.defaults.people import person_view
from app.rules.refs import structure_ref


def register(registry):
    """Register the overrides"""
    @registry.view("person")
    def _view(person):
        return person_view(person).model_copy(update={"responsibilities": tuple(
            {"target": structure_ref(link.target), "code": link.position.generic_code}
            for link in person.responsibilities
        )})
