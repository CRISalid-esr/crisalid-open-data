"""Presents each link of a person as links of the two other natures"""
from app.rules.defaults.people import person_view


def register(registry):
    """Register the overrides"""
    @registry.view("person")
    def _view(person):
        view = person_view(person)
        memberships, employments, responsibilities = (
            tuple({"target": link.target} for link in links)
            for links in (view.memberships, view.employments, view.responsibilities)
        )
        return view.model_copy(update={
            "memberships": employments + responsibilities,
            "employments": memberships + responsibilities,
            "responsibilities": tuple(
                link | {"code": "D30"} for link in memberships + employments
            ),
        })
