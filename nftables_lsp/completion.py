"""Contextual keyword completion from the Bison first-token catalog."""

from functools import lru_cache
import json
from pathlib import Path
import re
import sysconfig

from lark.exceptions import UnexpectedInput
from nftables_lark.parser import build_parser

from .analysis import LINE_BREAK, position

CATALOG_NAME = "first_tokens_all.json"
WORD = re.compile(r"[A-Za-z0-9_-]+")
WORD_BEFORE_CARET = re.compile(WORD.pattern + r"\Z")
KEYWORD = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
COMMENT_OR_STRING = re.compile(r'#[^\r\n]*|"(?:\\.|[^"\\])*("|\Z)', re.DOTALL)
COMPLETION_KIND_KEYWORD = 14


@lru_cache(maxsize=1)
def keyword_spellings() -> dict[str, tuple[str, ...]]:
    catalog = Path(__file__).resolve().parents[1] / "doc/autocompletion" / CATALOG_NAME
    if not catalog.is_file():
        catalog = Path(sysconfig.get_path("data")) / "share/nftables-lsp" / CATALOG_NAME
    terminals = json.loads(catalog.read_text(encoding="utf-8"))["terminals"]
    return {
        name: tuple(spelling for spelling in terminal["spellings"] if KEYWORD.fullmatch(spelling))
        for name, terminal in terminals.items()
        if terminal["kind"] == "literal"
    }


def caret_offset(source: str, line: int, character: int) -> int | None:
    if line < 0 or character < 0:
        return None
    start = 0
    for _ in range(line):
        boundary = LINE_BREAK.search(source, start)
        if boundary is None:
            return None
        start = boundary.end()
    boundary = LINE_BREAK.search(source, start)
    end = boundary.start() if boundary else len(source)
    units = 0
    for offset in range(start, end):
        if units == character:
            return offset
        units += 2 if ord(source[offset]) > 0xFFFF else 1
        if units > character:
            return None
    return end


def complete(source: str, caret: dict) -> list[dict]:
    offset = caret_offset(source, caret["line"], caret["character"])
    if offset is None:
        return []
    before = source[:offset]
    if any(span.end() == offset and span.group(1) is None
           for span in COMMENT_OR_STRING.finditer(before)):
        return []
    partial = WORD_BEFORE_CARET.search(before)
    start = partial.start() if partial else offset
    prefix = source[start:offset]
    suffix = WORD.match(source, offset)
    end = suffix.end() if suffix else offset

    parser = build_parser()
    interactive = parser.parse_interactive(source[:start])
    try:
        interactive.exhaust_lexer()
    except UnexpectedInput:
        return []

    catalog = keyword_spellings()
    keywords = set()
    for terminal in interactive.accepts() & catalog.keys():
        # Shared names can still use different spellings in the two grammars.
        pattern = parser.get_terminal(terminal).pattern.to_regexp()
        keywords.update(
            spelling for spelling in catalog[terminal]
            if spelling.startswith(prefix) and re.fullmatch(pattern, spelling)
        )
    edit_range = {"start": position(source, start), "end": position(source, end)}
    return [
        {"label": keyword, "kind": COMPLETION_KIND_KEYWORD,
         "textEdit": {"range": edit_range, "newText": keyword}}
        for keyword in sorted(keywords)
    ]
