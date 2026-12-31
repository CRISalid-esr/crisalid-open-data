import json
import logging
from typing import TextIO

from loguru import logger


class _Forward(logging.Handler):
    """Passes the records of the libraries on, without their tracebacks."""

    def emit(self, record: logging.LogRecord) -> None:
        level = "ERROR" if record.levelno >= logging.ERROR else "WARNING"
        logger.bind(logger=record.name).log(level, "{}", record.getMessage())


def configure_logging(stream: TextIO, level: str = "INFO") -> None:
    """
    Log to a stream, one JSON object per line: time, level, message and fields. The
    warnings and errors that libraries send to the standard `logging` module are included.

    :param stream: standard output, or standard error when a report uses standard output
    :param level: lowest level to log
    """
    def write(message) -> None:
        record = message.record
        # Tracebacks are left out: they may show data
        line = {
            "time": record["time"].isoformat(),
            "level": record["level"].name,
            "message": record["message"],
        } | record["extra"]
        print(json.dumps(line, ensure_ascii=False, default=str), file=stream, flush=True)

    logger.remove()
    logger.add(write, level=level)
    root = logging.getLogger()
    for handler in [item for item in root.handlers if isinstance(item, _Forward)]:
        root.removeHandler(handler)
    root.addHandler(_Forward(logging.WARNING))
