"""Presents the inclusions of a structure as memberships"""
from app.rules.defaults.structures import structure_view


def register(registry):
    """Register the overrides"""
    @registry.view("structure")
    def _view(structure):
        view = structure_view(structure)
        return view.model_copy(update={
            "part_of": (), "member_of": tuple({"target": link.target} for link in view.part_of),
        })
