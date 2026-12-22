"""httpx transports that send each request through the next proxy in a pool."""

import httpx

from ._transports import make

RotatingTransport, AsyncRotatingTransport = make(httpx, __name__)
