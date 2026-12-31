import json

import pytest
from aio_pika.exceptions import ChannelInvalidStateError

from app.messaging.handler import SignalHandler
from app.messaging.listener import process
from tests.fakes import FakeSource
from tests.test_evaluation import LAB
from tests.test_messaging.test_signals import body, key
from tests.test_pipeline import LAB_IRI, pipeline


class FakeMessage:
    """Records what becomes of a message"""

    def __init__(self, content, redelivered=False, lost=False):
        self.routing_key, self.body, self.redelivered = key(), content, redelivered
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
    await sync.sync(LAB)
    await process(FakeMessage(body(uid=LAB)), SignalHandler(sync))
    assert source.referrer_reads == []
    await process(FakeMessage(body(uid=LAB), redelivered=True), SignalHandler(sync))
    assert LAB in source.referrer_reads
