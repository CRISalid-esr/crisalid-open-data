"""Presents the memberships of a person as employments"""
from app.rules.defaults.people import person_view


def register(registry):
    """Register the overrides"""
    @registry.view("person")
    def _view(person):
        view = person_view(person)
        return view.model_copy(update={
            "memberships": (),
            "employments": tuple({"target": link.target} for link in view.memberships),
        })
