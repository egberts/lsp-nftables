import io
import json
from pathlib import Path
import re

import pytest
from nftables_lark.parser import build_parser

from nftables_lsp.completion import complete, hover
from nftables_lsp.protocol import read_message, write_message
from nftables_lsp.server import serve


DOC = Path(__file__).resolve().parents[1] / "doc"


def request(source, character):
    return complete(source, {"line": 0, "character": character})


def keyword_shifts(graph, state):
    pattern = rf'^  {state} -> \d+ \[style=solid label="\\"([^"\\]+)\\""\]'
    return set(re.findall(pattern, graph, re.MULTILINE))


def assert_shared_keyword_help(source):
    caret = {"line": source.count("\n"), "character": len(source.rsplit("\n", 1)[-1])}
    for item in complete(source, caret, "markdown"):
        word = item["label"]
        info = hover(source + word, caret, "markdown")
        assert info is not None, (source, word)
        assert info["contents"] == item["documentation"], (source, word)
        assert "nftables manual" in info["contents"]["value"], (source, word)


def test_top_level_keywords_match_bison_state_one_and_scanner():
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    scanner = (DOC / "scanner.l").read_text(encoding="utf-8")
    grammar = (DOC / "parser_bison.y").read_text(encoding="utf-8")
    shifts = keyword_shifts(graph, 1)
    assert r'1 -> "1R462" [label="[\"string\", \"last\"]"' in graph
    assert re.search(r"^identifier\s*:\s*STRING\s*\|\s*LAST\b", grammar, re.MULTILINE)
    assert re.search(r'^<\*>"last"[^\n]*\breturn LAST;', scanner, re.MULTILINE)
    expected = shifts - {"end of file", "newline", "semicolon"}
    assert len(expected) == 39
    terminal_names = {
        spelling: terminal
        for terminal, spelling in re.findall(
            r'^%token[ \t]+([A-Z][A-Z0-9_]*)[ \t]+"([^"\n]+)"', grammar, re.MULTILINE
        )
    }
    parser = build_parser()
    for word in sorted(expected):
        terminal = terminal_names[word]
        assert re.search(
            rf'^(?:<\*>)?"{re.escape(word)}"[^\n]*\breturn {terminal};', scanner, re.MULTILINE
        ), word
        tokens = parser.parse_interactive(word + " ").exhaust_lexer()
        assert [(token.type, str(token)) for token in tokens] == [(terminal, word)], word

    for source in ("", "  ", "# comment\n  ", "table inet demo {}\n", "table inet demo {}; "):
        position = {"line": source.count("\n"), "character": len(source.rsplit("\n", 1)[-1])}
        assert {item["label"] for item in complete(source, position)} == expected

    prefixes = {word[:end] for word in expected for end in range(1, len(word) + 1)}
    for prefix in sorted(prefixes):
        items = request(prefix, len(prefix))
        assert [item["label"] for item in items] == sorted(
            word for word in expected if word.startswith(prefix)
        ), prefix
        for item in items:
            assert item["textEdit"] == {
                "range": {
                    "start": {"line": 0, "character": 0},
                    "end": {"line": 0, "character": len(prefix)},
                },
                "newText": item["label"],
            }
    assert request("las", 3) == []
    assert_shared_keyword_help("")


def test_top_level_completion_requires_a_statement_separator():
    for source in ("table inet demo ", "table inet demo {} ", "table inet demo {} ta"):
        assert request(source, len(source)) == []
    continued = "table inet demo {} \\\n ta"
    assert complete(continued, {"line": 1, "character": 3}) == []
    rule = "ip demo input counter "
    assert [item["label"] for item in request(rule + "lim", len(rule) + 3)] == ["limit"]
    assert request(rule + "tab", len(rule) + 3) == []
    assert request("table inet demo { las", 21) == []


@pytest.mark.parametrize(
    ("verb", "state", "count"),
    [
        ("add", 20, 20), ("replace", 21, 1), ("create", 22, 13), ("insert", 23, 1),
        ("delete", 24, 14), ("get", 25, 1), ("list", 26, 28), ("reset", 27, 9), ("flush", 28, 7),
        ("rename", 29, 1), ("describe", 30, 61), ("import", 31, 4), ("export", 32, 4),
        ("destroy", 33, 14), ("monitor", 34, 12),
    ],
)
def test_verb_keywords_match_bison_state(verb, state, count):
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    catalog_file = DOC / f"autocompletion/first_tokens_{verb}_cmd.json"
    catalog = json.loads(catalog_file.read_text(encoding="utf-8"))
    expected = keyword_shifts(graph, state) - {
        "@", "number", "string", "quoted string", "string with a trailing asterisk",
    }
    if verb == "monitor":
        # Empty event and object alternatives expose later shifts immediately.
        assert '34 -> "34R243" [style=solid]' in graph
        assert '34 -> 304 [style=dashed label="monitor_event"]' in graph
        assert '304 -> "304R246" [style=solid]' in graph
        assert '304 -> 868 [style=dashed label="monitor_object"]' in graph
        expected |= keyword_shifts(graph, 304) | keyword_shifts(graph, 868)
    assert len(expected) == count
    catalog_words = {
        spelling
        for name in catalog["first_tokens"]
        if name != "LAST" and catalog["terminals"][name]["kind"] == "literal"
        for spelling in catalog["terminals"][name]["spellings"]
        if re.fullmatch(r"[a-z][a-z0-9_-]*", spelling)
    }
    if verb == "describe":
        # Global scanner aliases share the IBRIDGENAME and OBRIDGENAME shifts.
        expected.update(("ibriport", "obriport"))
        assert "secpath" in catalog_words  # This alias requires the meta scanner state.
        catalog_words.remove("secpath")
    assert expected == catalog_words

    for source in (f"{verb} ", f"table inet demo {{}}; {verb} ",
                   f"table inet demo {{}}\n{verb} ", f"{verb} \\\n "):
        caret = {"line": source.count("\n"), "character": len(source.rsplit("\n", 1)[-1])}
        assert {item["label"] for item in complete(source, caret)} == expected
    assert_shared_keyword_help(f"{verb} ")


def test_add_target_replaces_the_prefix_and_preserves_other_contexts():
    items = request("add ta", 6)
    assert [item["label"] for item in items] == ["table"]
    assert items[0]["textEdit"] == {
        "range": {"start": {"line": 0, "character": 4}, "end": {"line": 0, "character": 6}},
        "newText": "table",
    }
    assert [item["label"] for item in request("add table in", 12)] == ["inet"]
    assert request("table inet demo {} add ta", 25) == []
    nested = "table inet demo { chain input { flow add ta"
    assert request(nested, len(nested)) == []


def test_add_table_families_match_bison_state_eleven():
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    assert '20 -> 11 [style=solid label="\\"table\\""]' in graph
    families = keyword_shifts(graph, 11)
    assert families == {"arp", "bridge", "inet", "ip", "ip6", "netdev"}
    for source in ("add table ", "add table \\\n ", "table inet demo {}; add table "):
        caret = {"line": source.count("\n"), "character": len(source.rsplit("\n", 1)[-1])}
        assert {item["label"] for item in complete(source, caret)} == families
        assert_shared_keyword_help(source)
    item, = request("add table in", 12)
    assert item["label"] == "inet"
    assert item["textEdit"] == {
        "range": {"start": {"line": 0, "character": 10}, "end": {"line": 0, "character": 12}},
        "newText": "inet",
    }
    assert request("add table inet ", 15) == []


def test_add_table_block_and_ct_targets_match_bison():
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    block_words = keyword_shifts(graph, 1518) - {"newline", "semicolon"}
    assert len(block_words) == 17
    for source in ("add table demo { ", "add table inet demo {\n chain c {};\n "):
        caret = {"line": source.count("\n"), "character": len(source.rsplit("\n", 1)[-1])}
        assert {item["label"] for item in complete(source, caret)} == block_words
        assert_shared_keyword_help(source)
    assert '1518 -> 1801 [style=solid label="\\"ct\\""]' in graph
    assert keyword_shifts(graph, 1801) == {"count", "expectation", "helper", "timeout"}
    source = "add table inet demo { ct "
    assert {item["label"] for item in request(source, len(source))} == keyword_shifts(graph, 1801)
    assert_shared_keyword_help(source)
    for source in ("add table demo { chain c {} ", "add table demo { comment \"demo\" "):
        assert request(source, len(source)) == []


@pytest.mark.parametrize(("header", "production"), [
    ("set s {", "set_block"), ("map m {", "map_block"), ("flowtable f {", "flowtable_block"),
    ("counter c {", "counter_block"), ("quota q {", "quota_block"), ("limit l {", "limit_block"),
    ("ct helper h {", "ct_helper_block"), ("ct timeout t {", "ct_timeout_block"),
    ("ct expectation e {", "ct_expect_block"), ("ct count c {", "connlimit_block"),
    ("secmark s {", "secmark_block"), ("synproxy s {", "synproxy_block"), ("tunnel t {", "tunnel_block"),
    ("tunnel t { erspan {", "erspan_block"), ("tunnel t { geneve {", "geneve_block"),
    ("tunnel t { vxlan {", "vxlan_block"),
])
def test_add_table_object_block_keywords_match_bison_catalog(header, production):
    catalog_path = DOC / f"autocompletion/first_tokens_{production}.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    expected = {
        spelling for terminal in catalog["first_tokens"]
        if terminal != "LAST" and catalog["terminals"][terminal]["kind"] == "literal"
        for spelling in catalog["terminals"][terminal]["spellings"]
        if re.fullmatch(r"[a-z][a-z0-9_-]*", spelling)
    }
    source = f"add table inet demo {{ {header} "
    assert {item["label"] for item in request(source, len(source))} == expected
    assert_shared_keyword_help(source)


@pytest.mark.parametrize(("suffix", "words"), [
    ("chain c { ", {"comment", "define", "devices", "flags", "include", "policy", "redefine", "type", "undefine"}),
    ("chain c { flags ", {"offload"}),
    ("flags ", {"dormant", "owner", "persist"}),
    ("flags dormant, ", {"dormant", "owner", "persist"}),
    ("set s { flags ", {"constant", "dynamic", "interval", "timeout"}),
    ("flowtable f { flags ", {"offload"}),
])
def test_add_table_documented_flags_and_non_rule_chain_options(suffix, words):
    source = "add table inet demo { " + suffix
    assert {item["label"] for item in request(source, len(source))} == words
    assert_shared_keyword_help(source)


def test_create_target_replaces_the_prefix_and_preserves_context():
    item, = request("create ta", 9)
    assert item["label"] == "table"
    assert item["textEdit"] == {
        "range": {"start": {"line": 0, "character": 7}, "end": {"line": 0, "character": 9}},
        "newText": "table",
    }
    assert request("create ru", 9) == []
    assert request("create in", 9) == []
    assert [item["label"] for item in request("create table in", 15)] == ["inet"]
    source = "table inet demo {} create ta"
    assert request(source, len(source)) == []


def test_insert_target_replaces_the_prefix_and_preserves_context():
    item, = request("insert ru", 9)
    assert item["label"] == "rule"
    assert item["textEdit"] == {
        "range": {"start": {"line": 0, "character": 7}, "end": {"line": 0, "character": 9}},
        "newText": "rule",
    }
    assert request("insert ta", 9) == []
    assert request("insert in", 9) == []
    assert [item["label"] for item in request("insert rule in", 14)] == ["inet"]
    source = "table inet demo {} insert ru"
    assert request(source, len(source)) == []


def test_replace_target_replaces_the_prefix_and_preserves_context():
    item, = request("replace ru", 10)
    assert item["label"] == "rule"
    assert item["textEdit"] == {
        "range": {"start": {"line": 0, "character": 8}, "end": {"line": 0, "character": 10}},
        "newText": "rule",
    }
    assert request("replace ta", 10) == []
    source = "table inet demo {} replace ru"
    assert request(source, len(source)) == []


def test_delete_target_replaces_the_prefix_and_preserves_context():
    items = request("delete ta", 9)
    assert [item["label"] for item in items] == ["table"]
    assert items[0]["textEdit"] == {
        "range": {"start": {"line": 0, "character": 7}, "end": {"line": 0, "character": 9}},
        "newText": "table",
    }
    assert request("delete tables", 13) == []
    assert [item["label"] for item in request("delete table in", 15)] == ["inet"]
    for source in ("table inet demo {} delete ta", "table inet demo { chain input { delete ta"):
        assert request(source, len(source)) == []


def test_get_target_replaces_the_prefix_and_preserves_context():
    assert [item["label"] for item in request("get el", 6)] == ["element"]
    assert request("get ta", 6) == []
    assert [item["label"] for item in request("get element in", 14)] == ["inet"]
    for source in ("table inet demo {} get el", "table inet demo { chain input { get el"):
        assert request(source, len(source)) == []


def test_destroy_target_replaces_the_prefix_and_preserves_context():
    item, = request("destroy ta", 10)
    assert item["label"] == "table"
    assert item["textEdit"] == {
        "range": {"start": {"line": 0, "character": 8}, "end": {"line": 0, "character": 10}},
        "newText": "table",
    }
    assert request("destroy tables", 14) == []
    assert [item["label"] for item in request("destroy table in", 16)] == ["inet"]
    for source in ("table inet demo {} destroy ta", "table inet demo { chain input { destroy ta"):
        assert request(source, len(source)) == []


def test_monitor_target_replaces_the_prefix_and_follows_option_order():
    item, = request("monitor tr", 10)
    assert item["label"] == "trace"
    assert item["textEdit"] == {
        "range": {"start": {"line": 0, "character": 8}, "end": {"line": 0, "character": 10}},
        "newText": "trace",
    }
    for source, expected in (
        ("monitor destroy ru", ["rules", "ruleset"]),
        ("monitor new rules ", ["json", "vm", "xml"]),
        ("monitor vm ", ["json"]),
        ("monitor json tr", []),
        ("table inet demo {} monitor tr", []),
    ):
        assert [item["label"] for item in request(source, len(source))] == expected


def test_list_targets_replace_the_prefix_and_preserve_family_completion():
    items = request("list ta", 7)
    assert [item["label"] for item in items] == ["table", "tables"]
    for item in items:
        assert item["textEdit"] == {
            "range": {"start": {"line": 0, "character": 5}, "end": {"line": 0, "character": 7}},
            "newText": item["label"],
        }
    assert request("list in", 7) == []
    assert [item["label"] for item in request("list table in", 13)] == ["inet"]
    assert [item["label"] for item in request("list tables in", 14)] == ["inet"]
    source = "table inet demo {} list ta"
    assert request(source, len(source)) == []


def test_flush_target_replaces_the_prefix_and_preserves_context():
    item, = request("flush ta", 8)
    assert item["label"] == "table"
    assert item["textEdit"] == {
        "range": {"start": {"line": 0, "character": 6}, "end": {"line": 0, "character": 8}},
        "newText": "table",
    }
    assert request("flush tables", 12) == []
    assert [item["label"] for item in request("flush table in", 14)] == ["inet"]
    assert [item["label"] for item in request("flush flow ta", 13)] == ["table"]
    source = "table inet demo {} flush ta"
    assert request(source, len(source)) == []


@pytest.mark.parametrize(("source", "expected"), [
    ("reset co", ["counter", "counters"]),
    ("reset ru", ["rule", "rules"]),
    ("rename ch", ["chain"]),
    ("describe ic", ["icmp", "icmpv6"]),
    ("describe se", []),
    ("import j", ["json"]),
    ("export x", ["xml"]),
    ("import ruleset j", ["json"]),
    ("export ruleset v", ["vm"]),
])
def test_command_prefixes_filter_keyword_choices(source, expected):
    items = request(source, len(source))
    assert [item["label"] for item in items] == expected
    for item in items:
        assert item["textEdit"] == {
            "range": {
                "start": {"line": 0, "character": source.rindex(" ") + 1},
                "end": {"line": 0, "character": len(source)},
            },
            "newText": item["label"],
        }


def test_keyword_completion_respects_context_and_edits():
    assert [item["label"] for item in request("ta", 2)] == ["table"]
    item, = request("table inxyz other", 8)
    assert item["label"] == "inet"
    assert item["textEdit"] == {
        "range": {"start": {"line": 0, "character": 6}, "end": {"line": 0, "character": 11}},
        "newText": "inet",
    }
    assert request("# table in", 10) == []
    assert request('include "table in', 17) == []
    assert request("table inet demo {}; %; table in", 31) == []

    prefix = 'table inet demo { comment "😀"; chain input { type filter hook input priority 0; policy '
    start = len(prefix.encode("utf-16-le")) // 2
    items = request(prefix + "d", start + 1)
    assert [item["label"] for item in items] == ["drop"]
    assert items[0]["textEdit"]["range"] == {
        "start": {"line": 0, "character": start}, "end": {"line": 0, "character": start + 1},
    }


def test_completion_uses_the_unsaved_buffer_and_clears_on_close():
    uri = "file:///completion.nft"
    document = {"uri": uri, "languageId": "nftables", "version": 1, "text": "table ip"}
    completion_params = {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 8}}
    wire = io.BytesIO()
    for message in [
        {"id": 1, "method": "initialize", "params": {"capabilities": {}}},
        {"method": "textDocument/didOpen", "params": {"textDocument": document}},
        {"method": "textDocument/didChange", "params": {
            "textDocument": {"uri": uri, "version": 2},
            "contentChanges": [{"text": "table in"}],
        }},
        {"id": 2, "method": "textDocument/completion", "params": {
            **completion_params, "context": {"triggerKind": 2, "triggerCharacter": "n"},
        }},
        {"method": "textDocument/didClose", "params": {"textDocument": {"uri": uri}}},
        {"id": 3, "method": "textDocument/completion", "params": completion_params},
        {"id": 4, "method": "shutdown"},
        {"method": "exit"},
    ]:
        write_message(wire, message)
    replies = io.BytesIO()
    wire.seek(0)
    assert serve(wire, replies) == 0
    replies.seek(0)
    provider = read_message(replies)["result"]["capabilities"]["completionProvider"]
    assert "i" in provider["triggerCharacters"]
    assert "n" in provider["triggerCharacters"]
    assert read_message(replies)["params"]["version"] == 1
    assert read_message(replies)["params"]["version"] == 2
    assert [item["label"] for item in read_message(replies)["result"]] == ["inet"]
    assert read_message(replies)["params"]["diagnostics"] == []
    assert read_message(replies)["result"] == []
