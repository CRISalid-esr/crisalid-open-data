from dataclasses import dataclass
from datetime import date
from typing import Callable


@dataclass(frozen=True)
class EvaluationContext:
    """
    What a condition may know beyond the entity itself. It comes from the caller, so that
    rules perform no input or output and decisions are reproducible.
    """
    today: date
    # is_published(entity_type, uid): whether another internal entity is published
    is_published: Callable[[str, str], bool]
