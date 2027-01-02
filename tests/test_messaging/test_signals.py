import json

import pytest

from app.messaging.signals import Action, InvalidMessageError, decode
from tests.helpers import PUBLIC_ID

PEOPLE = "people.person"


def key(action="updated", mode="batch", name="structures.structure"):
    """Build a routing key"""
    return f"event.{name}.{action}.{mode}"


def body(**fields):
    """Build the content of a message, shaped as IKG does"""
    return json.dumps({
        "type": "research_unit", "event": "updated",
        "fields": {"uid": "local-1", "public_id": PUBLIC_ID, "long_labels": ["HIDDEN"]} | fields,
    }).encode()


def person_body(**fields):
    """Build the content of a message about a person, shaped as IKG does"""
    return json.dumps({"type": "person", "event": "updated", "fields": {
        "uid": "local-1", "public_id": PUBLIC_ID, "external": False,
        "display_name": "HIDDEN", "first_name": "HIDDEN", "last_name": "HIDDEN",
        "identifiers": [{"type": "orcid", "value": "HIDDEN"}],
        "memberships": [], "employments": [], "responsibilities": [],
    } | fields}).encode()


@pytest.mark.parametrize("name, content, entity_type", [
    ("structures.structure", body(), "structure"), (PEOPLE, person_body(), "person"),
])
@pytest.mark.parametrize("mode", ["interactive", "batch"])
@pytest.mark.parametrize("action", ["created", "updated", "deleted", "unchanged"])
def test_actions_and_modes(action, mode, name, content, entity_type):
    signal = decode(key(action, mode, name), content)
    assert signal.model_dump() == {
        "entity_type": entity_type, "action": Action(action), "uid": "local-1",
        "public_id": PUBLIC_ID,
    }


def test_public_id_is_optional():
    assert decode(key(), body(public_id=None)).public_id is None
    assert decode(key(), b'{"fields": {"uid": "local-1"}}').public_id is None


def test_external_person():
    signal = decode(key(name=PEOPLE), person_body(external=True, public_id=None))
    assert (signal.entity_type, signal.uid, signal.public_id) == ("person", "local-1", None)


@pytest.mark.parametrize("fields", [
    {"uid": None}, {"uid": ["HIDDEN"]}, {"public_id": {"a": "HIDDEN"}},
])
def test_unreadable_person_message(fields):
    with pytest.raises(InvalidMessageError) as caught:
        decode(key(name=PEOPLE), person_body(**fields))
    assert "HIDDEN" not in str(caught.value) and caught.value.__cause__ is None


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
    "event.documents.document.updated.batch", key(name="people.structure"),
    key("merged", name=PEOPLE), "event.people.person.updated", "event.peopleXperson.updated.batch",
])
def test_unknown_routing_key(routing_key):
    with pytest.raises(InvalidMessageError, match="routing key"):
        decode(routing_key, body())
