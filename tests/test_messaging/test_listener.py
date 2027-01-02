import asyncio
import json

import pytest
from aio_pika.exceptions import ChannelInvalidStateError

from app.messaging import listener
from app.messaging.handler import SignalHandler
from app.messaging.listener import ConsumptionProbe, declare, process
from tests.fakes import FakePeople, FakeSource
from tests.helpers import person
from tests.test_evaluation import LAB
from tests.test_impact import AUTHOR
from tests.test_messaging.test_signals import PEOPLE, body, key, person_body
from tests.test_pipeline import LAB_IRI, pipeline


class FakeMessage:
    """Records what becomes of a message"""

    def __init__(self, content, redelivered=False, lost=False, routing_key=key()):
        self.routing_key, self.body, self.redelivered = routing_key, content, redelivered
        self.lost = lost
        self.outcome = None

    async def ack(self):
        """Acknowledge"""
        self._settle("ack")

    async def reject(self, requeue=False):
        """Reject"""
        self._settle("requeue" if requeue else "reject")

    def _settle(self, outcome):
        if self.lost:
            raise ChannelInvalidStateError("closed")
        self.outcome = outcome


async def test_success():
    sync = pipeline()
    message = FakeMessage(body(uid=LAB))
    await process(message, SignalHandler(sync))
    assert message.outcome == "ack" and await sync.store.has_graph(LAB_IRI)


@pytest.mark.parametrize("content, uid", [
    (b"HIDDEN", None),
    (body(uid=LAB), LAB),  # invalid data in the source
    (body(uid="unknown", public_id="HIDDEN"), "unknown"),
])
async def test_failure_is_set_aside(logs, content, uid):
    source = FakeSource()
    source.failing.add(LAB)
    message = FakeMessage(content)
    await process(message, SignalHandler(pipeline(source)))
    assert message.outcome == "reject"
    [line] = logs()
    assert (line["level"], line["routing_key"], line.get("uid")) == ("ERROR", key(), uid)
    assert "HIDDEN" not in json.dumps(line)


async def test_failure_about_a_person_hides_personal_data(logs):
    people = FakePeople()
    people.failing.add(AUTHOR)
    routing_key = key(name=PEOPLE)
    message = FakeMessage(person_body(uid=AUTHOR), routing_key=routing_key)
    await process(message, SignalHandler(pipeline(people=people)))
    assert message.outcome == "reject"
    [line] = logs()
    assert (line["level"], line["routing_key"], line["entity_type"], line["uid"]) == (
        "ERROR", routing_key, "person", AUTHOR
    )
    assert "HIDDEN" not in json.dumps(line) and "Camille" not in json.dumps(line)


async def test_external_person_is_acknowledged():
    people = FakePeople({"ext": person(uid="ext", external=True, has_documents=True)})
    sync = pipeline(people=people)
    message = FakeMessage(
        person_body(uid="ext", external=True, public_id=None), routing_key=key(name=PEOPLE)
    )
    await process(message, SignalHandler(sync))
    assert message.outcome == "ack" and sync.store.writes == []


async def test_message_of_an_unexpected_error_is_not_logged(logs):
    class Broken(SignalHandler):
        """Fails in an unexpected way"""
        async def handle(self, signal, redelivered=False):
            raise KeyError("HIDDEN")

    message = FakeMessage(body(uid=LAB))
    await process(message, Broken(pipeline()))
    assert message.outcome == "reject"
    [line] = logs()
    assert "KeyError" in line["message"] and "HIDDEN" not in json.dumps(line)


@pytest.mark.parametrize("content", [body(uid=LAB), b"HIDDEN"])
async def test_lost_connection(logs, content):
    await process(FakeMessage(content, lost=True), SignalHandler(pipeline()))
    last = logs()[-1]
    assert last["level"] == "WARNING" and "will come back" in last["message"]
    assert "HIDDEN" not in json.dumps(logs())


async def test_redelivery_is_passed_on():
    source = FakeSource()
    sync = pipeline(source)
    await sync.sync("structure", LAB)
    await process(FakeMessage(body(uid=LAB)), SignalHandler(sync))
    assert source.referrer_reads == []
    await process(FakeMessage(body(uid=LAB), redelivered=True), SignalHandler(sync))
    assert LAB in source.referrer_reads


class FakeChannel:
    """Stands for both the channel and the one under it"""

    def __init__(self, consumers=(), is_closed=False, error=None, ready=True):
        self.consumers = {tag: None for tag in consumers}
        self.is_closed, self.error, self.ready = is_closed, error, ready

    async def get_underlay_channel(self):
        """Wait while the connection is being restored"""
        if self.error:
            raise self.error
        if not self.ready:
            await asyncio.Event().wait()
        return self


@pytest.mark.parametrize("channel, expected", [
    (None, False),
    (FakeChannel(["tag"]), True),
    (FakeChannel(), False),
    (FakeChannel(["tag"], is_closed=True), False),
    (FakeChannel(["tag"], error=ChannelInvalidStateError("closed")), False),
])
async def test_probe(channel, expected):
    probe = ConsumptionProbe()
    probe.channel = channel
    assert await probe.is_consuming() is expected


async def test_probe_does_not_wait_for_the_connection(monkeypatch):
    monkeypatch.setattr(listener, "_PROBE_SECONDS", 0.05)
    probe = ConsumptionProbe()
    probe.channel = FakeChannel(["tag"], ready=False)
    async with asyncio.timeout(1):
        assert await probe.is_consuming() is False


class FakeBroker:
    """Stands for a channel, and records the declarations made on it"""

    def __init__(self):
        self.queues, self.bindings = [], []

    async def declare_exchange(self, name, _type, durable):
        """Declare an exchange"""
        assert durable
        return name

    async def declare_queue(self, name, durable, arguments):
        """Declare a queue"""
        assert durable
        self.queues.append((name, arguments))
        return FakeQueue(name, self.bindings)


class FakeQueue:  # pylint: disable=too-few-public-methods
    """Records its bindings"""

    def __init__(self, name, bindings):
        self.name, self.bindings = name, bindings

    async def bind(self, exchange, routing_key):
        """Bind the queue"""
        self.bindings.append((exchange, self.name, routing_key))


async def test_declarations():
    broker = FakeBroker()
    queue = await declare(broker)
    assert queue.name == "crisalid-open-data"
    # Other arguments than those of crisalid-deployment would be refused by the broker
    assert broker.queues == [
        ("dlq.crisalid-open-data", {"x-consumer-timeout": 43_200_000}),
        ("crisalid-open-data", {
            "x-consumer-timeout": 43_200_000, "x-dead-letter-exchange": "dlx.graph",
            "x-dead-letter-routing-key": "crisalid-open-data",
        }),
    ]
    assert broker.bindings == [
        ("dlx.graph", "dlq.crisalid-open-data", "crisalid-open-data"),
        ("graph", "crisalid-open-data", "event.structures.structure.*.*"),
        ("graph", "crisalid-open-data", "event.people.person.*.*"),
    ]
