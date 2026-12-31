import json
from typing import TextIO

from loguru import logger


def configure_logging(stream: TextIO, level: str = "INFO") -> None:
    """
    Log to a stream, one JSON object per line: time, level, message and fields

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
