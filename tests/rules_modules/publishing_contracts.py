"""Publishes the codes that describe a type of contract"""
from app.rules.defaults.people import CONTRACT_CODES, person_view


def register(registry):
    """Register the overrides"""
    @registry.view("person")
    def _view(person):
        view = person_view(person)
        codes = {item.value: item for item in CONTRACT_CODES}
        return view.model_copy(update={"employments": tuple(
            link.model_copy(update={"position": codes.get(source.position_code, link.position)})
            for link, source in zip(view.employments, person.employments, strict=True)
        )})
