"""
Connection to the message broker. This is the only module that knows about it.
"""
from typing import Any, Dict

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractIncomingMessage, AbstractQueue
from aio_pika.exceptions import CONNECTION_EXCEPTIONS
from loguru import logger

from app.messaging.handler import SignalHandler, failure_reason
from app.messaging.signals import decode
from app.settings.app_settings import AppSettings

EXCHANGE = "graph"
DEAD_LETTER_EXCHANGE = "dlx.graph"
QUEUE = "crisalid-open-data"
DEAD_LETTER_QUEUE = "dlq.crisalid-open-data"
BINDING = "event.structures.structure.*.*"

# The queues are also declared by crisalid-deployment: with other arguments, the broker
# would refuse the declaration
_DEAD_LETTER_ARGUMENTS: Dict[str, Any] = {"x-consumer-timeout": 43_200_000}
_ARGUMENTS: Dict[str, Any] = _DEAD_LETTER_ARGUMENTS | {
    "x-dead-letter-exchange": DEAD_LETTER_EXCHANGE,
    "x-dead-letter-routing-key": QUEUE,
}

_PREFETCH = 10
_TIMEOUT_SECONDS = 30


class ListenerError(Exception):
    """The broker cannot be used."""


async def listen(settings: AppSettings, handler: SignalHandler) -> None:
    """
    Handle the messages of the queue one at a time, until cancelled. A lost connection is
    restored without end once consumption has started.

    :param settings: settings, those of the broker included
    :param handler: handles what the messages signal
    :raises ListenerError: if the broker cannot be used
    """
    try:
        connection = await aio_pika.connect_robust(
            host=settings.amqp_host, port=settings.amqp_port, login=settings.amqp_user,
            password=settings.amqp_password.get_secret_value(), timeout=_TIMEOUT_SECONDS,
        )
        async with connection:
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=_PREFETCH)
            queue = await declare(channel)
            async with queue.iterator() as messages:
                logger.bind(queue=QUEUE).info("Listening to structure events")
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
    await queue.bind(events, routing_key=BINDING)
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
        log = log.bind(uid=signal.uid)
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
