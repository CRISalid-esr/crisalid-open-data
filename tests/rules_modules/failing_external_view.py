"""Replaces the public view of external structures with one that fails"""


def register(registry):
    """Register the overrides"""
    @registry.view("external-structure")
    def _view(structure):
        raise RuntimeError(f"about {structure.uid}")
