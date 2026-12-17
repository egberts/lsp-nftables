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


def keyword_shift_targets(graph, state):
    pattern = rf'^  {state} -> (\d+) \[style=solid label="\\"([^"\\]+)\\""\]'
    return {word: int(target) for target, word in re.findall(pattern, graph, re.MULTILINE)}


def keyword_shifts(graph, state):
    return set(keyword_shift_targets(graph, state))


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

    # The empty base_cmd verb and explicit ADD both enter the same add_cmd states.
    assert re.search(r"^base_cmd\s*:\s*/\* empty \*/\s*add_cmd", grammar, re.MULTILINE)
    assert '1 -> 49 [style=dashed label="add_cmd"]' in graph
    assert '20 -> 73 [style=dashed label="add_cmd"]' in graph
    implicit = keyword_shift_targets(graph, 1)
    explicit = keyword_shift_targets(graph, implicit["add"])
    assert len(explicit) == 20
    assert {word: implicit[word] for word in explicit} == explicit
    for word, state in explicit.items():
        for verb in ("", "add "):
            source = verb + word
            assert word in {item["label"] for item in request(source, len(source))}
            assert hover(source, {"line": 0, "character": len(verb)}) is not None
            source += " "
            assert {item["label"] for item in request(source, len(source))} == keyword_shifts(graph, state), source
            assert_shared_keyword_help(source)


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


@pytest.mark.parametrize("verb", ["", "add "])
def test_add_table_families_match_bison_state_eleven(verb):
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    assert '20 -> 11 [style=solid label="\\"table\\""]' in graph
    families = keyword_shifts(graph, 11)
    assert families == {"arp", "bridge", "inet", "ip", "ip6", "netdev"}
    statement = verb + "table "
    for source in (statement, statement + "\\\n ", "table inet demo {}; " + statement):
        caret = {"line": source.count("\n"), "character": len(source.rsplit("\n", 1)[-1])}
        assert {item["label"] for item in complete(source, caret)} == families
        assert_shared_keyword_help(source)
    item, = request(statement + "in", len(statement) + 2)
    assert item["label"] == "inet"
    assert item["textEdit"] == {
        "range": {
            "start": {"line": 0, "character": len(statement)},
            "end": {"line": 0, "character": len(statement) + 2},
        },
        "newText": "inet",
    }
    assert request(statement + "inet ", len(statement) + 5) == []


@pytest.mark.parametrize("verb", ["", "add "])
def test_add_table_block_and_ct_targets_match_bison(verb):
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    block_words = keyword_shifts(graph, 1518) - {"newline", "semicolon"}
    assert len(block_words) == 17
    for source in (verb + "table demo { ", verb + "table inet demo {\n chain c {};\n "):
        caret = {"line": source.count("\n"), "character": len(source.rsplit("\n", 1)[-1])}
        assert {item["label"] for item in complete(source, caret)} == block_words
        assert_shared_keyword_help(source)
    assert '1518 -> 1801 [style=solid label="\\"ct\\""]' in graph
    assert keyword_shifts(graph, 1801) == {"count", "expectation", "helper", "timeout"}
    source = verb + "table inet demo { ct "
    assert {item["label"] for item in request(source, len(source))} == keyword_shifts(graph, 1801)
    assert_shared_keyword_help(source)
    for source in ("table demo { chain c {} ", "table demo { comment \"demo\" "):
        assert request(verb + source, len(verb + source)) == []


@pytest.mark.parametrize("verb", ["", "add "])
@pytest.mark.parametrize(("header", "production"), [
    ("set s {", "set_block"), ("map m {", "map_block"), ("flowtable f {", "flowtable_block"),
    ("counter c {", "counter_block"), ("quota q {", "quota_block"), ("limit l {", "limit_block"),
    ("ct helper h {", "ct_helper_block"), ("ct timeout t {", "ct_timeout_block"),
    ("ct expectation e {", "ct_expect_block"), ("ct count c {", "connlimit_block"),
    ("secmark s {", "secmark_block"), ("synproxy s {", "synproxy_block"), ("tunnel t {", "tunnel_block"),
    ("tunnel t { erspan {", "erspan_block"), ("tunnel t { geneve {", "geneve_block"),
    ("tunnel t { vxlan {", "vxlan_block"),
])
def test_add_table_object_block_keywords_match_bison_catalog(verb, header, production):
    catalog_path = DOC / f"autocompletion/first_tokens_{production}.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    expected = {
        spelling for terminal in catalog["first_tokens"]
        if terminal != "LAST" and catalog["terminals"][terminal]["kind"] == "literal"
        for spelling in catalog["terminals"][terminal]["spellings"]
        if re.fullmatch(r"[a-z][a-z0-9_-]*", spelling)
    }
    # Reuse the same object block as a top-level declaration and as a table item.
    words = header.split()
    name_index = 2 if words[0] == "ct" else 1
    declaration = " ".join([*words[:name_index], "inet", "demo", *words[name_index:]])
    for source in (f"{verb}table inet demo {{ {header} ", f"{verb}{declaration} "):
        assert {item["label"] for item in request(source, len(source))} == expected, source
        assert_shared_keyword_help(source)


@pytest.mark.parametrize("verb", ["", "add "])
@pytest.mark.parametrize(("suffix", "words"), [
    ("chain c { ", {"comment", "define", "devices", "flags", "include", "policy", "redefine", "type", "undefine"}),
    ("chain c { flags ", {"offload"}),
    ("flags ", {"dormant", "owner", "persist"}),
    ("flags dormant, ", {"dormant", "owner", "persist"}),
    ("set s { flags ", {"constant", "dynamic", "interval", "timeout"}),
    ("flowtable f { flags ", {"offload"}),
])
def test_add_table_documented_flags_and_non_rule_chain_options(verb, suffix, words):
    source = verb + "table inet demo { " + suffix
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


@pytest.mark.parametrize("verb", ["delete", "destroy"])
@pytest.mark.parametrize(("target", "delete_state", "destroy_state", "handle_state"), [
    ("table", 93, 287, 470), ("chain", 94, 288, 474), ("set", 96, 290, 479),
    ("map", 98, 292, 479), ("element", 97, 291, None), ("flowtable", 99, 293, 484),
    ("counter", 101, 295, 466), ("quota", 104, 298, 466), ("limit", 103, 297, 466),
    ("secmark", 105, 299, 466), ("synproxy", 92, 286, 466), ("tunnel", 102, 296, 466),
    ("ct count", 488, 852, 466), ("ct helper", 491, 853, None),
    ("ct timeout", 491, 853, None), ("ct expectation", 491, 853, None),
])
def test_removal_reference_keywords_match_bison(verb, target, delete_state, destroy_state, handle_state):
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    family_state = delete_state if verb == "delete" else destroy_state
    if verb == "destroy" and target == "map":
        assert '292 -> 67 [style=dashed label="table_spec"]' in graph
        assert "handle" not in keyword_shifts(graph, 67)
        handle_state = None
    prefix = f"{verb} {target} "
    families = keyword_shifts(graph, family_state)
    assert families == keyword_shifts(graph, 11)
    handles = keyword_shifts(graph, handle_state) - {"string", "last"} if handle_state else set()
    assert handles == ({"handle"} if handle_state else set())
    # A table handle follows the family, which Bison can reduce to its default.
    assert {item["label"] for item in request(prefix, len(prefix))} == (
        families | handles if target == "table" else families
    )
    assert_shared_keyword_help(prefix)
    for family in ("", "inet "):
        object_table = "" if target == "table" else "demo "
        source = f"{prefix}{family}{object_table}"
        if source != prefix:
            assert {item["label"] for item in request(source, len(source))} == handles
        if handles:
            assert_shared_keyword_help(source)
            item, = request(source + "ha", len(source) + 2)
            assert item["label"] == "handle"
            assert item["textEdit"]["range"] == {
                "start": {"line": 0, "character": len(source)},
                "end": {"line": 0, "character": len(source) + 2},
            }
            complete_reference = source + "handle 10 "
            assert request(complete_reference, len(complete_reference)) == []


@pytest.mark.parametrize(("verb", "state"), [("delete", 100), ("destroy", 294)])
def test_removal_ct_types_and_rule_and_block_boundaries(verb, state):
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    types = keyword_shifts(graph, state)
    assert types == {"count", "expectation", "helper", "timeout"}
    prefix = f"{verb} ct "
    assert {item["label"] for item in request(prefix, len(prefix))} == types
    assert_shared_keyword_help(prefix)
    assert [item["label"] for item in request(prefix + "he", len(prefix) + 2)] == ["helper"]
    assert_shared_keyword_help(f"table inet demo {{}}; {verb} chain inet demo ")
    for tail in (
        "rule ", "rule inet demo input ", "flowtable inet demo ft0 {\n ",
        "element inet demo addresses { ", "element inet demo addresses ",
        "set inet demo addresses ", "map inet demo named ",
    ):
        source = f"{verb} {tail}"
        caret = {"line": source.count("\n"), "character": len(source.rsplit("\n", 1)[-1])}
        assert complete(source, caret) == [], source
        assert hover(source + "handle", caret) is None, source
    assert {item["label"] for item in complete(
        f"{verb} flowtable inet demo ft0 {{}};\n", {"line": 1, "character": 0}
    )} == keyword_shifts(graph, 1) - {"end of file", "newline", "semicolon"}
    if verb == "delete":
        assert complete("delete chain inet demo input {\n ", {"line": 1, "character": 1}) == []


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


def test_list_reference_keywords_match_bison():
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    for target, state in keyword_shift_targets(graph, 26).items():
        source = f"list {target} "
        expected = keyword_shifts(graph, state)
        if target == "hooks":
            # The optional family can reduce to empty before the device shift.
            assert '110 -> 501 [style=dashed label="ruleset_spec"]' in graph
            expected |= keyword_shifts(graph, 501)
        assert {item["label"] for item in request(source, len(source))} == expected, source
        assert_shared_keyword_help(source)

    families = keyword_shifts(graph, 11)
    ct_table = keyword_shifts(graph, 528)
    for source, expected in (
        ("list ct helper ", keyword_shifts(graph, 527)),
        ("list ct helpers ", ct_table),
        ("list ct count ", keyword_shifts(graph, 523)),
        ("list ct counts ", keyword_shifts(graph, 525)),
        ("list ct timeout ", families | ct_table),
        ("list ct expectation ", families | ct_table),
        ("list ct helpers table ", keyword_shifts(graph, 1159)),
        ("list ct timeout table ", keyword_shifts(graph, 1159)),
        ("list ct expectation table ", keyword_shifts(graph, 1159)),
        ("list ct counts table ", keyword_shifts(graph, 505)),
        ("list chains table ", keyword_shifts(graph, 505)),
        ("list flow table ", keyword_shifts(graph, 517)),
        ("list flow tables ", keyword_shifts(graph, 518)),
        ("list hooks netdev ", keyword_shifts(graph, 501)),
    ):
        assert {item["label"] for item in request(source, len(source))} == expected, source
        assert_shared_keyword_help(source)


@pytest.mark.parametrize(("source", "label"), [
    ("list ct helpers ta", "table"), ("list ct timeout in", "inet"),
    ("list hooks netdev de", "device"), ("list chains table br", "bridge"),
])
def test_list_reference_completion_replaces_the_prefix(source, label):
    item, = request(source, len(source))
    assert item["label"] == label
    assert item["textEdit"] == {
        "range": {
            "start": {"line": 0, "character": source.rindex(" ") + 1},
            "end": {"line": 0, "character": len(source)},
        },
        "newText": label,
    }


def test_list_completion_stops_after_names_and_at_rule_and_block_boundaries():
    for source in (
        "list rule ", "list chain inet demo input ", "list chain inet demo input { ",
        "list hooks netdev device eth0 ", "list ct helpers table inet demo ",
        "list ct timeout inet demo named ", "list flow table inet demo named ",
        "list tables inet ", "list chains table inet demo ",
    ):
        assert request(source, len(source)) == [], source


@pytest.mark.parametrize(("declaration", "hook", "device", "priorities"), [
    ("table demo { chain c {", "input", "", {"raw": -300, "mangle": -150, "filter": 0, "security": 50}),
    ("add table ip demo { chain c {", "prerouting", "",
     {"raw": -300, "mangle": -150, "dstnat": -100, "filter": 0, "security": 50}),
    ("add chain ip6 demo c {", "postrouting", "",
     {"raw": -300, "mangle": -150, "filter": 0, "security": 50, "srcnat": 100}),
    ("create chain inet demo c {", "input", "", {"raw": -300, "mangle": -150, "filter": 0, "security": 50}),
    ("table bridge demo { chain c {", "prerouting", "", {"dstnat": -300, "filter": -200}),
    ("chain bridge demo c {", "postrouting", "", {"filter": -200, "srcnat": 300}),
    ("chain bridge demo c {", "output", "", {"filter": -200, "out": 100}),
    ("chain arp demo c {", "input", "", {"filter": 0}),
    ("chain netdev demo c {", "ingress", " device eth0", {"filter": 0}),
    ("create table netdev demo { chain c {", "egress", ' devices = { "eth0", "eth1" }', {"filter": 0}),
])
def test_base_chain_priority_mnemonics_and_hover(declaration, hook, device, priorities):
    source = f"{declaration} type filter hook {hook}{device} priority "
    items = request(source, len(source))
    assert {item["label"] for item in items} == priorities.keys()
    for item in items:
        name = item["label"]
        info = hover(source + name + " + 5;", {"line": 0, "character": len(source)})
        assert info["contents"] == item["documentation"]
        assert f"resolves to {priorities[name]} " in info["contents"]["value"]
        assert info["range"] == {
            "start": {"line": 0, "character": len(source)},
            "end": {"line": 0, "character": len(source) + len(name)},
        }


def test_priority_mnemonics_are_specific_to_base_chains():
    prefix = "table inet demo { chain c { type filter hook input priority "
    item, = request(prefix + "ma", len(prefix) + 2)
    assert item["label"] == "mangle"
    assert item["textEdit"]["range"]["start"]["character"] == len(prefix)
    for source in (
        "table inet demo { flowtable f { hook ingress priority ",
        "table inet demo { chain c { meta priority ", prefix + "0 ", prefix + "filter + ",
    ):
        labels = {item["label"] for item in request(source, len(source))}
        assert labels.isdisjoint({"raw", "mangle", "dstnat", "filter", "security", "srcnat", "out"}), source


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


def test_flush_reference_keywords_match_bison():
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    scanner = (DOC / "scanner.l").read_text(encoding="utf-8")
    assert re.search(r'^<\*>"meter"[^\n]*\breturn METER;', scanner, re.MULTILINE)
    for target, state in keyword_shift_targets(graph, 28).items():
        source = f"flush {target} "
        assert {item["label"] for item in request(source, len(source))} == keyword_shifts(graph, state), source
        assert_shared_keyword_help(source)

    flow_state = keyword_shift_targets(graph, 28)["flow"]
    flow_table_state = keyword_shift_targets(graph, flow_state)["table"]
    source = "table inet demo {}; flush flow table "
    assert {item["label"] for item in request(source, len(source))} == keyword_shifts(graph, flow_table_state)
    assert_shared_keyword_help(source)
    item, = request(source + "br", len(source) + 2)
    assert item["label"] == "bridge"
    assert item["textEdit"]["range"]["start"]["character"] == len(source)


def test_flush_completion_stops_at_the_reference_boundary():
    for source in (
        "flush table inet demo ", "flush table inet demo { ", "flush chain inet demo input ",
        "flush chain inet demo input { ", "flush set inet demo addresses ", "flush map demo named ",
        "flush flow table inet demo named ", "flush meter inet demo named ", "flush ruleset inet ",
        "flush rule ", "flush flowtable ", "flush flow tables ",
    ):
        assert request(source, len(source)) == [], source
    source = "flush ruleset inet;\n"
    caret = {"line": 1, "character": 0}
    assert [item["label"] for item in complete(source, caret)] == [
        item["label"] for item in request("", 0)
    ]


def test_reset_reference_keywords_match_bison():
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    targets = keyword_shift_targets(graph, 27)
    for target, state in targets.items():
        if target == "rule":
            assert f'{state} -> 541 [style=dashed label="ruleid_spec"]' in graph
            continue
        source = f"reset {target} "
        assert {item["label"] for item in request(source, len(source))} == keyword_shifts(graph, state), source
        assert_shared_keyword_help(source)

    for target in ("counters", "quotas", "rules"):
        for scope in keyword_shifts(graph, targets[target]) & {"table", "chain"}:
            state = keyword_shift_targets(graph, targets[target])[scope]
            source = f"table inet demo {{}}; reset {target} {scope} "
            assert {item["label"] for item in request(source, len(source))} == keyword_shifts(graph, state)
            assert_shared_keyword_help(source)


@pytest.mark.parametrize(("source", "label"), [
    ("reset counters ta", "table"), ("reset quotas table in", "inet"),
    ("reset rules ch", "chain"), ("reset rules table br", "bridge"),
    ("reset rules chain ne", "netdev"), ("reset element ar", "arp"),
])
def test_reset_reference_completion_replaces_the_prefix(source, label):
    item, = request(source, len(source))
    assert item["label"] == label
    assert item["textEdit"] == {
        "range": {
            "start": {"line": 0, "character": source.rindex(" ") + 1},
            "end": {"line": 0, "character": len(source)},
        },
        "newText": label,
    }


def test_reset_completion_stops_at_rule_and_block_boundaries():
    for source in (
        "reset rule ", "reset rule inet demo input ", "reset element inet demo addresses ",
        "reset element inet demo addresses { ", "reset element inet demo addresses {\n ",
        "reset set inet demo addresses ", "reset map inet demo named ",
        "reset counters table inet demo ", "reset quotas inet demo ",
        "reset rules inet ", "reset rules inet demo ", "reset rules chain inet demo input ",
    ):
        caret = {"line": source.count("\n"), "character": len(source.rsplit("\n", 1)[-1])}
        assert complete(source, caret) == [], source
        assert hover(source + "handle", caret) is None, source

    caret = {"line": 1, "character": 0}
    assert [item["label"] for item in complete("reset rules chain inet demo input;\n", caret)] == [
        item["label"] for item in request("", 0)
    ]


def test_rename_reference_keywords_match_bison():
    graph = (DOC / "nftables-tokens-first-level.dot").read_text(encoding="utf-8")
    targets = keyword_shift_targets(graph, 29)
    assert set(targets) == {"chain"}
    state = targets["chain"]
    families = keyword_shifts(graph, state)
    assert families == keyword_shifts(graph, 11) == {"arp", "bridge", "inet", "ip", "ip6", "netdev"}
    assert f'{state} -> 562 [style=dashed label="chain_spec"]' in graph
    assert keyword_shifts(graph, 562) == {"string", "last"}
    assert keyword_shifts(graph, 1170) == set()
    for source in ("rename chain ", "rename chain \\\n ", "table inet demo {}; rename chain "):
        caret = {"line": source.count("\n"), "character": len(source.rsplit("\n", 1)[-1])}
        assert {item["label"] for item in complete(source, caret)} == families
        assert_shared_keyword_help(source)

    source = "rename chain in"
    item, = request(source, len(source))
    assert item["label"] == "inet"
    assert item["textEdit"] == {
        "range": {"start": {"line": 0, "character": 13}, "end": {"line": 0, "character": 15}},
        "newText": "inet",
    }


def test_rename_completion_stops_at_the_chain_identifiers():
    for source in (
        "rename chain inet ", "rename chain demo ", "rename chain inet demo ",
        "rename chain demo old ", "rename chain inet demo old ", "rename chain inet demo old new ",
        "rename chain inet demo old new { ", "rename rule ", "rename table ",
    ):
        assert request(source, len(source)) == [], source
        assert hover(source + "arp", {"line": 0, "character": len(source)}) is None, source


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
