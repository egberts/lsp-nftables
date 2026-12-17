"""Translate source-based parser diagnostics into LSP coordinates."""

import re

from lark.exceptions import UnexpectedInput
from nftables_lark import parse

LINE_BREAK = re.compile(r"\r\n|\n|\r")


def position(source: str, offset: int) -> dict:
    # Lark offsets count Python characters. LSP defaults to UTF-16 code units.
    lines = LINE_BREAK.split(source[:offset])
    return {"line": len(lines) - 1, "character": len(lines[-1].encode("utf-16-le")) // 2}


def diagnostics(source: str, source_name: str) -> list[dict]:
    try:
        parse(source, source_name=source_name, resolve_includes=False)
    except UnexpectedInput as error:
        token = getattr(error, "token", None)
        token_type = getattr(token, "type", None)
        if token_type == "$END":
            start = end = len(source)
            message = "Unexpected end of ruleset"
        else:
            start = min(len(source), max(0, error.pos_in_stream))
            if token_type == "NEWLINE":
                end = start
                message = "Incomplete statement before end of line"
            else:
                token_end = getattr(token, "end_pos", None)
                end = min(len(source), max(start + 1, token_end or 0))
                message = f"Unexpected input {source[start:end]!r}"
        return [{
            "range": {"start": position(source, start), "end": position(source, end)},
            "severity": 1,
            "source": "nftables-lsp",
            "code": "syntax",
            "message": message,
        }]
    return []
