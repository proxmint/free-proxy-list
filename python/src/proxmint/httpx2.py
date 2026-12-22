"""HTTPX2 transports that send each request through the next proxy in a pool."""

import httpx2

from ._transports import make

RotatingTransport, AsyncRotatingTransport = make(httpx2, __name__)
