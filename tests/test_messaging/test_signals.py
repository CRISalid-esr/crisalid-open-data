import json

import pytest

from app.messaging.signals import Action, InvalidMessageError, decode
from tests.helpers import PUBLIC_ID


def key(action="updated", mode="batch"):
    """Build a routing key"""
    return f"event.structures.structure.{action}.{mode}"


def body(**fields):
    """Build the content of a message, shaped as IKG does"""
    return json.dumps({
        "type": "research_unit", "event": "updated",
        "fields": {"uid": "local-1", "public_id": PUBLIC_ID, "long_labels": ["HIDDEN"]} | fields,
    }).encode()


@pytest.mark.parametrize("mode", ["interactive", "batch"])
@pytest.mark.parametrize("action", ["created", "updated", "deleted", "unchanged"])
def test_actions_and_modes(action, mode):
    signal = decode(key(action, mode), body())
    assert signal.model_dump() == {
        "entity_type": "structure", "action": Action(action), "uid": "local-1",
        "public_id": PUBLIC_ID,
    }


def test_public_id_is_optional():
    assert decode(key(), body(public_id=None)).public_id is None
    assert decode(key(), b'{"fields": {"uid": "local-1"}}').public_id is None


@pytest.mark.parametrize("content", [
    b"", b"HIDDEN", b"\xff\xfe", b"[]", b"null", b'{"HIDDEN": 1}', b'{"fields": "HIDDEN"}',
    b'{"fields": {"name": "HIDDEN"}}', body(uid=None), body(uid=""), body(uid=["HIDDEN"]),
    body(public_id={"a": "HIDDEN"}),
])
def test_unreadable_message(content):
    with pytest.raises(InvalidMessageError) as caught:
        decode(key(), content)
    assert "HIDDEN" not in str(caught.value)
    assert caught.value.__cause__ is None


@pytest.mark.parametrize("routing_key", [
    None, "", key("merged"), key(mode="other"), f"{key()}.more",
    "event.people.person.updated.batch",
])
def test_unknown_routing_key(routing_key):
    with pytest.raises(InvalidMessageError, match="routing key"):
        decode(routing_key, body())
