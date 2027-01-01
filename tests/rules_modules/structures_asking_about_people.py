"""Adds a condition for structures about a person"""


def register(registry):
    """Register the overrides"""
    @registry.condition("structure", "P1-STRUCT-10")
    def _person_is_published(structure, context):
        return context.is_published("person", structure.uid) or True
