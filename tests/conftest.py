import io
import json

import pytest
from loguru import logger

from app.logs import configure_logging


@pytest.fixture(name="logs")
def _logs():
    """Give a function that returns the log lines written so far, parsed"""
    stream = io.StringIO()
    configure_logging(stream)
    yield lambda: [json.loads(line) for line in stream.getvalue().splitlines()]
    logger.remove()
