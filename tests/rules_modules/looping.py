"""Adds conditions about the parent and the supervision of a structure"""


def register(registry):
    """Register the overrides"""
    @registry.condition("structure", "P1-STRUCT-10")
    def _targets_are_published(structure, context):
        links = (*structure.part_of, *structure.member_of)
        return all(context.is_published("structure", link.target.uid) for link in links)
