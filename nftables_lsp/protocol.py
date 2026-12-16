"""LSP message framing shared by stdio and the debugger's TCP connection."""

import json
from typing import BinaryIO

MAX_HEADER_BYTES = 8192
MAX_MESSAGE_BYTES = 16 * 1024 * 1024


def read_message(stream: BinaryIO) -> dict | None:
    headers = {}
    remaining = MAX_HEADER_BYTES
    while True:
        line = stream.readline(remaining + 1)
        if not line and not headers:
            return None
        remaining -= len(line)
        if remaining < 0 or not line.endswith(b"\r\n"):
            raise ValueError("Invalid LSP header")
        if line == b"\r\n":
            break
        name, value = line.decode("ascii").split(":", 1)
        headers[name.lower()] = value.strip()

    length = int(headers.get("content-length", "0"))
    if not 0 < length <= MAX_MESSAGE_BYTES:
        raise ValueError("Invalid LSP Content-Length")
    payload = stream.read(length)
    if len(payload) != length:
        raise ValueError("Incomplete LSP message")
    return json.loads(payload)


def write_message(stream: BinaryIO, message: dict) -> None:
    payload = json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False).encode("utf-8")
    stream.write(f"Content-Length: {len(payload)}\r\n\r\n".encode("ascii"))
    stream.write(payload)
    stream.flush()
