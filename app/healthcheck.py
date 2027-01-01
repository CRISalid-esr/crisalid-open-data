"""
Ask the health endpoint of the listener on this machine: status 0 if it is healthy, 1 in any
other case. It is run again and again by container engines, so it only loads the standard
library.
"""
import http.client
import os
import sys
from typing import Optional

_TIMEOUT_SECONDS = 3


def check() -> Optional[str]:
    """
    Ask the endpoint

    :return: why the listener is not healthy, or None if it is
    """
    port = os.environ.get("HEALTH_PORT", "").strip()
    if not port:
        return "HEALTH_PORT is not set"
    try:
        # Unlike urllib, http.client ignores the proxy variables
        connection = http.client.HTTPConnection("127.0.0.1", int(port), timeout=_TIMEOUT_SECONDS)
        connection.request("GET", "/health")
        status = connection.getresponse().status
    except (OSError, ValueError, OverflowError, http.client.HTTPException) as error:
        return f"No answer: {type(error).__name__}"
    return None if status == http.client.OK else f"Status {status}"


if __name__ == "__main__":
    sys.exit(check())
