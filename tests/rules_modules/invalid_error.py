"""Invalid: fails while registering"""


def register(registry):
    """Register the overrides"""
    raise KeyError("registry")
