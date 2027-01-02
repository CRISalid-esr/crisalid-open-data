"""Adds links of its own to the public view of people"""
from app.rules.defaults.people import person_view


def register(registry):
    """Register the overrides"""
    @registry.view("person")
    def _view(person):
        target = {"kind": "structure", "identifier": "99999999-9999-4999-8999-999999999999"}
        view = person_view(person)
        return view.model_copy(update={
            "memberships": (*view.memberships, {"target": target}),
            "employments": (*view.employments, {"target": target}),
            "responsibilities": (*view.responsibilities, {"target": target, "code": "D30"}),
        })
