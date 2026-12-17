"""Contextual keyword completion and hover."""

from functools import lru_cache
import json
from pathlib import Path
import re
import sysconfig

from lark import Token
from lark.exceptions import UnexpectedInput
from nftables_lark.parser import build_parser

from .analysis import LINE_BREAK, position
from .documentation import keyword_help

CATALOG_NAME = "first_tokens_all.json"
TOP_LEVEL_MARKERS = {"$END", "TABLE", "INCLUDE"}
STATEMENT_SEPARATORS = {"NEWLINE", "SEMICOLON"}
VERB_PRODUCTIONS = {
    "ADD": "add_cmd",        # Bison state 20.
    "REPLACE": "replace_cmd",  # Bison state 21.
    "CREATE": "create_cmd",  # Bison state 22.
    "INSERT": "insert_cmd",  # Bison state 23.
    "DELETE": "delete_cmd",  # Bison state 24.
    "GET": "get_cmd",        # Bison state 25.
    "LIST": "list_cmd",      # Bison state 26.
    "RESET": "reset_cmd",    # Bison state 27.
    "FLUSH": "flush_cmd",    # Bison state 28.
    "RENAME": "rename_cmd",  # Bison state 29.
    "DESCRIBE": "describe_cmd",  # Bison state 30.
    "IMPORT": "import_cmd",  # Bison state 31.
    "EXPORT": "export_cmd",  # Bison state 32.
    "DESTROY": "destroy_cmd",  # Bison state 33.
    "MONITOR": "monitor_cmd",  # Bison state 34 and its nullable alternatives.
}
TABLE_OBJECT_BLOCKS = {
    ("CHAIN",): "chain_options",
    ("SET",): "set_block",
    ("MAP",): "map_block",
    ("FLOWTABLE",): "flowtable_block",
    ("COUNTER",): "counter_block",
    ("QUOTA",): "quota_block",
    ("CT", "HELPER"): "ct_helper_block",
    ("CT", "TIMEOUT"): "ct_timeout_block",
    ("CT", "EXPECTATION"): "ct_expect_block",
    ("CT", "COUNT"): "connlimit_block",
    ("LIMIT",): "limit_block",
    ("SECMARK",): "secmark_block",
    ("SYNPROXY",): "synproxy_block",
    ("TUNNEL",): "tunnel_block",
}
TUNNEL_BLOCKS = {"ERSPAN": "erspan_block", "GENEVE": "geneve_block", "VXLAN": "vxlan_block"}
# Bison parses these as STRING and resolves their names in parse_table_flag().
TABLE_FLAG_NAMES = frozenset({"dormant", "owner", "persist"})
WORD = re.compile(r"[A-Za-z0-9_-]+")
WORD_BEFORE_CARET = re.compile(WORD.pattern + r"\Z")
KEYWORD = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
COMMENT_OR_STRING = re.compile(r'#[^\r\n]*|"(?:\\.|[^"\\])*("|\Z)', re.DOTALL)
NEXT_WORD = re.compile(r"(?:[ \t\f]|\\\r?\n)+([A-Za-z0-9_-]+)")
COMPLETION_KIND_KEYWORD = 14


@lru_cache(maxsize=1)
def completion_catalog() -> tuple[dict[str, tuple[str, ...]], dict[str, frozenset[str]]]:
    catalog = Path(__file__).resolve().parents[1] / "doc/autocompletion" / CATALOG_NAME
    if not catalog.is_file():
        catalog = Path(sysconfig.get_path("data")) / "share/nftables-lsp" / CATALOG_NAME
    data = json.loads(catalog.read_text(encoding="utf-8"))
    spellings = {
        name: tuple(spelling for spelling in terminal["spellings"] if KEYWORD.fullmatch(spelling))
        for name, terminal in data["terminals"].items()
        if terminal["kind"] == "literal"
    }
    first_tokens = {
        name: frozenset(data["nonterminals"][name]["first_tokens"])
        for name in (
            "input", "stmt", *VERB_PRODUCTIONS.values(), "family_spec_explicit", "table_block",
            "common_block", "hook_spec", "policy_spec", "flags_spec", "comment_spec",
            "ct_obj_type", "set_flag", *TUNNEL_BLOCKS.values(),
            *(block for block in TABLE_OBJECT_BLOCKS.values() if block != "chain_options"),
        )
    }
    first_tokens["table_ct_type"] = first_tokens["ct_obj_type"] | {"COUNT"}
    first_tokens["chain_options"] = frozenset({"DEVICES"}).union(*(
        first_tokens[name] for name in ("common_block", "hook_spec", "policy_spec", "flags_spec", "comment_spec")
    ))
    first_tokens["offload_flag"] = frozenset({"OFFLOAD"})
    return spellings, first_tokens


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


def word_at_caret(source: str, caret: dict) -> tuple[int, int, int] | None:
    offset = caret_offset(source, caret["line"], caret["character"])
    if offset is None:
        return None
    before = source[:offset]
    if any(span.end() == offset and span.group(1) is None
           for span in COMMENT_OR_STRING.finditer(before)):
        return None
    partial = WORD_BEFORE_CARET.search(before)
    start = partial.start() if partial else offset
    suffix = WORD.match(source, offset)
    end = suffix.end() if suffix else offset
    return start, offset, end


def add_table_context(tokens: list[Token], accepted: set[str]) -> tuple[set[str], str | None] | None:
    # Only braces opened by these declarations introduce a completion scope.
    # Other braces can contain data literals, expressions, or anonymous chains.
    scopes: list[tuple[int, tuple[str, ...]]] = []
    start = 0
    for index, token in enumerate(tokens):
        if token.type == "LBRACE":
            scopes.append((start, tuple(part.type for part in tokens[start:index])))
            start = index + 1
        elif token.type == "RBRACE":
            start, _ = scopes.pop()
        elif token.type in STATEMENT_SEPARATORS:
            start = index + 1

    item = tuple(token.type for token in tokens[start:])
    if not scopes:
        if item == ("ADD", "TABLE"):
            return accepted, "family_spec_explicit"  # Bison state 11.
        return None
    if scopes[0][1][:2] != ("ADD", "TABLE"):
        return None

    block = "table_block"
    if len(scopes) > 1:
        block = TABLE_OBJECT_BLOCKS.get(scopes[1][1][:-1])
        if len(scopes) == 3 and block == "tunnel_block" and len(scopes[2][1]) == 1:
            block = TUNNEL_BLOCKS.get(scopes[2][1][0])
        elif len(scopes) > 2:
            return None
    if block is None:
        return None
    if not item:
        return accepted, block
    if block == "table_block" and item == ("CT",):
        return accepted, "table_ct_type"  # Bison state 1801.
    if item[0] == "FLAGS" and item[-1] in {"FLAGS", "COMMA"} and "IDENT" in accepted:
        flag_context = {
            "table_block": "table_flags",
            "set_block": "set_flag",
            "map_block": "set_flag",
        }.get(block)
        if flag_context is not None:
            return accepted, flag_context
        if item == ("FLAGS",) and block in {"chain_options", "flowtable_block"}:
            return accepted, "offload_flag"
    if block == "table_block":
        # Bison requires a separator after table options and object declarations.
        _, first_tokens = completion_catalog()
        return accepted - first_tokens[block], None
    return None


def keyword_context(before: str) -> tuple[set[str], str | None] | None:
    interactive = build_parser().parse_interactive(before)
    try:
        tokens = interactive.exhaust_lexer()
    except UnexpectedInput:
        return None

    accepted = interactive.accepts()
    top_level = TOP_LEVEL_MARKERS <= accepted
    after_separator = not tokens or tokens[-1].type in STATEMENT_SEPARATORS
    production = None
    if top_level and after_separator:
        production = "input"  # Bison state 1.
    elif tokens and tokens[-1].type in VERB_PRODUCTIONS:
        command = VERB_PRODUCTIONS[tokens[-1].type]
        _, first_tokens = completion_catalog()
        # A shared target identifies a command context. Nested set and flow
        # operations expect an object reference after their verb.
        if accepted & first_tokens[command]:
            if len(tokens) > 1 and tokens[-2].type not in STATEMENT_SEPARATORS:
                return None
            production = command
    if production is None:
        table_context = add_table_context(tokens, accepted)
        if table_context is not None:
            return table_context
        for index in range(len(tokens) - 1, -1, -1):
            token_type = tokens[index].type
            if token_type in STATEMENT_SEPARATORS:
                break
            if token_type == "MONITOR" and (index == 0 or tokens[index - 1].type in STATEMENT_SEPARATORS):
                production = "monitor_cmd"
                break
    return accepted, production


def keyword_candidates(accepted: set[str], production: str | None) -> set[str]:
    if production == "table_flags":
        return set(TABLE_FLAG_NAMES)
    spellings, first_tokens = completion_catalog()
    keywords = set()

    if production is not None:
        # LAST can stand in for an identifier, so leave it out of keyword suggestions.
        candidates = first_tokens[production] - {"LAST"}
        if production == "monitor_cmd":
            candidates &= accepted
        keywords.update(word for token in candidates for word in spellings.get(token, ()))
        if production == "describe_cmd":
            # The catalog includes IPSEC's secpath alias from SCANSTATE_META.
            keywords.discard("secpath")
    else:
        if TOP_LEVEL_MARKERS <= accepted:
            # Lark can start another line before Bison's required separator.
            # Keep overlapping rule keywords when a rule statement can follow.
            command_tokens = first_tokens["input"]
            if {"ACCEPT", "DROP"} <= accepted:
                command_tokens -= first_tokens["stmt"]
            accepted = accepted - command_tokens
        parser = build_parser()
        for terminal in accepted & spellings.keys():
            # Shared names can still use different spellings in the two grammars.
            pattern = parser.get_terminal(terminal).pattern.to_regexp()
            keywords.update(word for word in spellings[terminal] if re.fullmatch(pattern, word))
    return keywords


def hover(source: str, caret: dict, markup: str = "plaintext") -> dict | None:
    word_range = word_at_caret(source, caret)
    if word_range is None:
        return None
    start, _, end = word_range
    if start == end:
        return None
    context = keyword_context(source[:start])
    if context is None:
        return None
    word = source[start:end]
    if word not in keyword_candidates(*context):
        return None
    _, production = context
    contents = keyword_help(production, word, markup)
    if production == "input" and word.upper() in VERB_PRODUCTIONS:
        target = NEXT_WORD.match(source, end)
        if target is not None:
            target_context = keyword_context(source[:target.start(1)])
            if target_context is not None and target[1] in keyword_candidates(*target_context):
                contents = keyword_help(target_context[1], target[1], markup) or contents
    if contents is None:
        return None
    return {
        "contents": contents,
        "range": {"start": position(source, start), "end": position(source, end)},
    }


def complete(source: str, caret: dict, markup: str = "plaintext") -> list[dict]:
    word_range = word_at_caret(source, caret)
    if word_range is None:
        return []
    start, offset, end = word_range
    context = keyword_context(source[:start])
    if context is None:
        return []
    _, production = context
    prefix = source[start:offset]
    keywords = keyword_candidates(*context)
    edit_range = {"start": position(source, start), "end": position(source, end)}
    items = []
    for keyword in sorted(word for word in keywords if word.startswith(prefix)):
        item = {"label": keyword, "kind": COMPLETION_KIND_KEYWORD,
                "textEdit": {"range": edit_range, "newText": keyword}}
        documentation = keyword_help(production, keyword, markup)
        if documentation is not None:
            item["documentation"] = documentation
        items.append(item)
    return items
