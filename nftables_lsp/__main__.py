"""Launch as an editor subprocess, as a debug listener, or as a file check."""

import argparse
import logging
from pathlib import Path
import socket
import sys

from .analysis import diagnostics
from .server import serve

LOG = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--stdio", action="store_true", help="use stdin/stdout (default)")
    mode.add_argument("--tcp", type=int, metavar="PORT", help="listen on 127.0.0.1 for one client")
    mode.add_argument("--check", type=Path, metavar="FILE", help="print syntax diagnostics for one file")
    parser.add_argument("--verbose", action="store_true", help="log LSP methods to stderr")
    options = parser.parse_args()
    if options.tcp is not None and not 0 <= options.tcp <= 65535:
        parser.error("--tcp expects a port between 0 and 65535")
    logging.basicConfig(level=logging.DEBUG if options.verbose else logging.INFO, stream=sys.stderr)

    try:
        if options.check is not None:
            problems = diagnostics(options.check.read_text(encoding="utf-8"), str(options.check))
            for problem in problems:
                start = problem["range"]["start"]
                print(f"{options.check}:{start['line'] + 1}:{start['character'] + 1}: "
                      f"{problem['message']}")
            return int(bool(problems))
        if options.tcp is not None:
            with socket.create_server(("127.0.0.1", options.tcp)) as listener:
                LOG.info("Listening on 127.0.0.1:%s", listener.getsockname()[1])
                connection, _ = listener.accept()
                with connection, connection.makefile("rb") as reader, connection.makefile("wb") as writer:
                    return serve(reader, writer)
        return serve(sys.stdin.buffer, sys.stdout.buffer)
    except (OSError, ValueError) as error:
        LOG.error("%s", error)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
