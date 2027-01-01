"""
Decoding of messages. A message is only a signal: it names an entity, and nothing else is
taken from it.
"""
import re
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.models.errors import describe_validation_error
from app.rules.entity_types import STRUCTURE


class InvalidMessageError(Exception):
    """A message that cannot be read. The error does not repeat its content."""


class Action(str, Enum):
    """What happened to the entity, according to the message."""
    CREATED = "created"
    UPDATED = "updated"
    DELETED = "deleted"
    UNCHANGED = "unchanged"


class Signal(BaseModel):
    """What is kept of a message."""
    model_config = ConfigDict(frozen=True)

    entity_type: str
    action: Action
    uid: str
    public_id: Optional[str] = None


class _Fields(BaseModel):
    """The other fields hold data, and are ignored."""
    uid: str = Field(min_length=1)
    public_id: Optional[str] = None


class _Envelope(BaseModel):
    fields: _Fields


# The mode makes no difference: nobody is waiting for the result
_ROUTING_KEY = re.compile(
    rf"event\.structures\.structure\.({'|'.join(Action)})\.(?:interactive|batch)"
)


def decode(routing_key: Optional[str], body: bytes) -> Signal:
    """
    Read a message

    :param routing_key: its routing key, which gives the action
    :param body: its content, in JSON
    :return: the signal
    :raises InvalidMessageError: if the message is not a structure event, or names none
    """
    match = _ROUTING_KEY.fullmatch(routing_key or "")
    if not match:
        raise InvalidMessageError("Unknown routing key")
    try:
        fields = _Envelope.model_validate_json(body).fields
    except ValidationError as error:
        # Not chained, since the original error holds the content
        raise InvalidMessageError(
            f"Invalid message: {describe_validation_error(error)}"
        ) from None
    return Signal(
        entity_type=STRUCTURE, action=Action(match[1]), uid=fields.uid,
        public_id=fields.public_id,
    )
