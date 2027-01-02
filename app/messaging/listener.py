"""
Connection to the message broker. This is the only module that knows about it.
"""
import asyncio
from typing import Any, Dict, Optional

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractIncomingMessage, AbstractQueue
from aio_pika.exceptions import CONNECTION_EXCEPTIONS
from loguru import logger

from app.messaging.handler import SignalHandler, failure_reason
from app.messaging.signals import ENTITY_TYPES_BY_NAME, decode
from app.settings.app_settings import AppSettings

EXCHANGE = "graph"
DEAD_LETTER_EXCHANGE = "dlx.graph"
QUEUE = "crisalid-open-data"
DEAD_LETTER_QUEUE = "dlq.crisalid-open-data"
BINDINGS = tuple(f"event.{name}.*.*" for name in ENTITY_TYPES_BY_NAME)

# The queues are also declared by crisalid-deployment: with other arguments, the broker
# would refuse the declaration
_DEAD_LETTER_ARGUMENTS: Dict[str, Any] = {"x-consumer-timeout": 43_200_000}
_ARGUMENTS: Dict[str, Any] = _DEAD_LETTER_ARGUMENTS | {
    "x-dead-letter-exchange": DEAD_LETTER_EXCHANGE,
    "x-dead-letter-routing-key": QUEUE,
}

_PREFETCH = 10
_TIMEOUT_SECONDS = 30
_PROBE_SECONDS = 1


class ListenerError(Exception):
    """The broker cannot be used."""


class ConsumptionProbe:  # pylint: disable=too-few-public-methods
    """Tells whether the queue is being consumed. `listen` fills it in."""

    def __init__(self) -> None:
        self.channel: Optional[AbstractChannel] = None

    async def is_consuming(self) -> bool:
        """
        :return: whether a consumer is registered on an open channel, at this moment
        """
        if self.channel is None:
            return False
        try:
            # This waits for as long as the connection is being restored
            async with asyncio.timeout(_PROBE_SECONDS):
                channel = await self.channel.get_underlay_channel()
        except CONNECTION_EXCEPTIONS:  # TimeoutError included, as an OSError
            return False
        return not channel.is_closed and bool(channel.consumers)


async def listen(
        settings: AppSettings, handler: SignalHandler, probe: ConsumptionProbe
) -> None:
    """
    Handle the messages of the queue one at a time, until cancelled. A lost connection is
    restored without end once consumption has started.

    :param settings: settings, those of the broker included
    :param handler: handles what the messages signal
    :param probe: told which channel to look at
    :raises ListenerError: if the broker cannot be used
    """
    try:
        connection = await aio_pika.connect_robust(
            host=settings.amqp_host, port=settings.amqp_port, login=settings.amqp_user,
            password=settings.amqp_password.get_secret_value(), timeout=_TIMEOUT_SECONDS,
        )
        async with connection:
            channel = await connection.channel()
            probe.channel = channel
            await channel.set_qos(prefetch_count=_PREFETCH)
            queue = await declare(channel)
            async with queue.iterator() as messages:
                logger.bind(queue=QUEUE).info("Listening to events")
                async for message in messages:
                    await process(message, handler)
    except CONNECTION_EXCEPTIONS as error:
        raise ListenerError(f"{type(error).__name__}: {error}") from error
    raise ListenerError("The consumption ended")


async def declare(channel: AbstractChannel) -> AbstractQueue:
    """
    Declare the exchanges, the queue and its dead-letter queue

    :param channel: an open channel
    :return: the queue to consume
    """
    topic = aio_pika.ExchangeType.TOPIC
    # Dead letters first, so that none is lost
    dead_letters = await channel.declare_exchange(DEAD_LETTER_EXCHANGE, topic, durable=True)
    dead_letter_queue = await channel.declare_queue(
        DEAD_LETTER_QUEUE, durable=True, arguments=_DEAD_LETTER_ARGUMENTS
    )
    await dead_letter_queue.bind(dead_letters, routing_key=QUEUE)
    events = await channel.declare_exchange(EXCHANGE, topic, durable=True)
    queue = await channel.declare_queue(QUEUE, durable=True, arguments=_ARGUMENTS)
    for binding in BINDINGS:  # added to those that the queue already has
        await queue.bind(events, routing_key=binding)
    return queue


async def process(message: AbstractIncomingMessage, handler: SignalHandler) -> None:
    """
    Handle a message, then acknowledge it, or send it to the dead-letter queue

    :param message: the message
    :param handler: handles what the message signals
    """
    log = logger.bind(routing_key=message.routing_key)
    handled = False
    try:
        signal = decode(message.routing_key, message.body)
        log = log.bind(entity_type=signal.entity_type, uid=signal.uid)
        await handler.handle(signal, bool(message.redelivered))
        handled = True
    except Exception as error:  # pylint: disable=broad-exception-caught
        log.error("Message set aside: {}", failure_reason(error))
    try:
        if handled:
            await message.ack()
        else:
            await message.reject(requeue=False)
    except CONNECTION_EXCEPTIONS as error:
        log.warning(
            "The connection was lost, the message will come back: {}", type(error).__name__
        )
