"""Replaces one default condition and adds others"""


def register(registry):
    """Register the overrides"""
    registry.condition("structure", "STRUCT-01", wording="Remplacée")(lambda s, c: True)
    registry.condition("structure", "P1-STRUCT-10")(lambda s, c: s.national_type != "UMR")
    registry.condition("structure", "P1-STRUCT-11", wording="Ajoutée")(
        lambda s, c: bool(s.long_labels)
    )
