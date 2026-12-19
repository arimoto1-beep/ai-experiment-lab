"""HTTPS JSON POST with a caller-chosen timeout, for clients added after experiment #40.

personal_api._http (frozen with #40) caps every request at 120 seconds, which is too short for long
reasoning outputs. This copy differs only in taking the timeout as an argument; error codes, the
response-size bound, the socket timer and the refusal to expose server error bodies are the same.
Clients call it as api_transport.post_json so that a run can wrap it to record request bodies.
"""

from http.client import HTTPSConnection, HTTPException
import json
import ssl
from threading import Timer
import time

from . import personal_api as base

ApiError = base.ApiError
DEFAULT_TIMEOUT = 600


def post_json(provider, key, path, payload, deadline, timeout=DEFAULT_TIMEOUT):
    timeout = min(timeout, deadline - time.monotonic())
    if timeout <= 0:
        raise ApiError("time_limit")
    # Explicit context also avoids inheriting SSLKEYLOGFILE.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    connection = HTTPSConnection(base.HOSTS[provider], timeout=timeout, context=context)
    connection.set_debuglevel(0)
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    if provider == "anthropic":
        headers["anthropic-version"] = base.ANTHROPIC_VERSION
    request_deadline = min(deadline, time.monotonic() + timeout)
    timer = None
    try:
        connection.connect()
        remaining = request_deadline - time.monotonic()
        if remaining <= 0:
            raise ApiError("time_limit")
        active_socket = connection.sock
        active_socket.settimeout(remaining)
        timer = Timer(remaining, base._close_socket, (active_socket,))
        timer.daemon = True
        timer.start()
        connection.request("POST", path, json.dumps(payload).encode("utf-8"), headers)
        with connection.getresponse() as response:
            if response.status != 200:
                raise ApiError(base._http_error(response.status))
            body = response.read(base.MAX_RESPONSE + 1)
            if len(body) > base.MAX_RESPONSE:
                raise ApiError("response_size_limit")
            result = json.loads(body)
            if not isinstance(result, dict):
                raise ApiError("invalid_response")
            return result
    except (OSError, HTTPException, ValueError, TypeError, KeyError, AttributeError):
        # Never expose server error bodies, response content or request headers.
        reason = "request_timeout" if time.monotonic() >= request_deadline else "transport_or_response_error"
        raise ApiError(reason) from None
    finally:
        if timer is not None:
            timer.cancel()
        connection.close()
