import io

import pytest

from nftables_lsp.completion import complete, hover
from nftables_lsp.protocol import read_message, write_message
from nftables_lsp.server import serve


def at(character):
    return {"line": 0, "character": character}


def test_table_declaration_hover_at_start_of_buffer():
    source = "table inet demo {}\n" + "# later edit\n" * 100 + "%\n"
    info = hover(source, at(0), "markdown")
    assert info["range"] == {"start": at(0), "end": at(5)}
    assert info["contents"]["value"].startswith("`table [family] <name> { … }`")
    item, = complete("ta", at(2), "markdown")
    assert item["documentation"] == info["contents"]
    assert hover(source, at(6))["contents"]["value"].startswith("[add] table inet <name>\n\nAddress family")


def test_replace_rule_hover_describes_required_handle():
    source = "replace rule"
    info = hover(source, at(8), "markdown")
    assert info["range"] == {"start": at(8), "end": at(12)}
    assert info["contents"]["value"].startswith(
        "`replace rule [family] <table> <chain> handle <id> <statement> …`"
    )
    assert hover(source, at(0), "markdown")["contents"] == info["contents"]


@pytest.mark.parametrize(("prefix", "keyword"), [
    ("add table ", "inet"),
    ("flush flow ", "table"),
    ("import ruleset ", "json"),
    ("export ruleset ", "vm"),
    ("table inet demo { chain input { type filter hook input priority 0; policy ", "drop"),
])
def test_contextual_keyword_help_after_command_targets(prefix, keyword):
    caret = at(len(prefix))
    info = hover(prefix + keyword, caret)
    assert info is not None
    item, = (item for item in complete(prefix, caret) if item["label"] == keyword)
    assert item["documentation"] == info["contents"]


def test_list_tables_hover_reuses_completion_documentation():
    source = 'include "😀"; list tables inet'
    start = len('include "😀"; list '.encode("utf-16-le")) // 2
    info = hover(source, at(start + 2), "markdown")
    assert info["range"] == {"start": at(start), "end": at(start + 6)}
    assert info["contents"] == {
        "kind": "markdown",
        "value": "`list tables [family]`\n\nList all nftables tables. "
                 "Supply an address family to restrict the list to that family.\n\n"
                 "[nftables manual](https://netfilter.org/projects/nftables/manpage.html)",
    }
    items = complete("list ta", at(7), "markdown")
    assert [item["label"] for item in items] == ["table", "tables"]
    assert items[1]["documentation"] == info["contents"]
    assert "`list table [family] <name>`" in items[0]["documentation"]["value"]
    assert hover("list tables inet", at(2), "markdown")["contents"] == info["contents"]


@pytest.mark.parametrize("markup", ["markdown", "plaintext"])
def test_get_element_hover_reuses_completion_documentation(markup):
    source = "get element inet demo addresses { 192.0.2.1 }"
    syntax = "get element [family] <table> <set> { <element>[, ...] }"
    info = hover(source, at(6), markup)
    assert info["range"] == {"start": at(4), "end": at(11)}
    assert info["contents"]["kind"] == markup
    help_text = info["contents"]["value"]
    assert help_text.splitlines()[0] == (f"`{syntax}`" if markup == "markdown" else syntax)
    assert "Look up elements in a named set." in help_text
    assert "https://netfilter.org/projects/nftables/manpage.html" in help_text
    assert hover(source, at(1), markup)["contents"] == info["contents"]
    item, = complete("get el", at(6), markup)
    assert item["label"] == "element"
    assert item["kind"] == 14
    assert item["textEdit"] == {
        "range": {"start": at(4), "end": at(6)}, "newText": "element",
    }
    assert item["documentation"] == info["contents"]


def test_every_destroy_target_has_shared_hover_and_completion_help():
    items = complete("destroy ", at(8), "markdown")
    assert len(items) == 14  # The completion suite checks these against Bison state 33.
    for item in items:
        target = item["label"]
        source = f"destroy {target}"
        info = hover(source, at(8), "markdown")
        assert info["range"] == {"start": at(8), "end": at(len(source))}
        assert info["contents"] == item["documentation"]
        assert hover(source, at(1), "markdown")["contents"] == info["contents"]
        *syntax, description, link = info["contents"]["value"].split("\n\n")
        assert syntax[0].startswith(f"`destroy {target} ")
        assert "Remove" in description
        assert link == "[nftables manual](https://netfilter.org/projects/nftables/manpage.html)"
        if target == "ct":
            assert "`destroy ct count [family] <table> { <name> | handle <id> }`" in syntax


def test_every_monitor_option_has_shared_hover_and_completion_help():
    items = complete("monitor ", at(8), "markdown")
    assert len(items) == 12  # The completion suite checks these against the Bison graph.
    for item in items:
        source = f"monitor {item['label']}"
        info = hover(source, at(8), "markdown")
        assert info["range"] == {"start": at(8), "end": at(len(source))}
        assert info["contents"] == item["documentation"]
        assert hover(source, at(0), "markdown")["contents"] == info["contents"]
        syntax, description, link = info["contents"]["value"].split("\n\n")
        assert syntax.startswith("`monitor ")
        assert description
        assert link == "[nftables manual](https://netfilter.org/projects/nftables/manpage.html)"

    source = "monitor destroy rules json"
    for option in ("rules", "json"):
        assert hover(source, at(source.index(option)))["contents"] == hover(
            f"monitor {option}", at(8)
        )["contents"]
    assert hover("monitor json trace", at(13)) is None


@pytest.mark.parametrize(("source", "character", "syntax"), [
    ("add", 1, "add <object> …"),
    ("delete", 1, "delete <object> …"),
    ("destroy", 1, "destroy <object> …"),
    ("list", 1, "list <object> …"),
    ("add table inet demo", 5, "add table [family] <name> [ { … } ]"),
    ("delete table inet demo", 8, "delete table [family] { <name> | handle <id> }"),
])
def test_verb_and_table_hover(source, character, syntax):
    contents = hover(source, at(character))["contents"]
    assert contents["kind"] == "plaintext"
    assert contents["value"].startswith(syntax + "\n\n")


def test_hover_skips_comments_strings_and_identifier_uses():
    for source in ('# list tables', 'include "list tables"', 'list table inet tables',
                   'table inet demo { chain input { delete table', 'add tables', 'list table inet table'):
        assert hover(source, at(source.rfind("table") + 1)) is None


def test_hover_uses_unsaved_document_and_client_markup_preferences():
    uri = "file:///hover.nft"
    identifier = {"uri": uri}
    wire = io.BytesIO()
    for message in [
        {"method": "initialize", "id": 1, "params": {"capabilities": {"textDocument": {
            "hover": {"contentFormat": ["markdown"]},
            "completion": {"completionItem": {"documentationFormat": ["plaintext"]}},
        }}}},
        {"method": "textDocument/didOpen", "params": {"textDocument": {
            **identifier, "version": 1, "text": "list ta",
        }}},
        {"method": "textDocument/completion", "id": 2, "params": {
            "textDocument": identifier, "position": at(7),
        }},
        {"method": "textDocument/didChange", "params": {
            "textDocument": {**identifier, "version": 2},
            "contentChanges": [{"text": "list tables inet\n" + "# later edit\n" * 100 + "%\n"}],
        }},
        {"method": "textDocument/hover", "id": 3, "params": {
            "textDocument": identifier, "position": at(7),
        }},
        {"method": "textDocument/hover", "id": 6, "params": {
            "textDocument": identifier, "position": at(0),
        }},
        {"method": "textDocument/didClose", "params": {"textDocument": identifier}},
        {"method": "textDocument/hover", "id": 4, "params": {
            "textDocument": identifier, "position": at(7),
        }},
        {"method": "shutdown", "id": 5},
        {"method": "exit"},
    ]:
        write_message(wire, message)

    wire.seek(0)
    replies = io.BytesIO()
    assert serve(wire, replies) == 0
    replies.seek(0)
    results = {}
    while (reply := read_message(replies)) is not None:
        if "id" in reply:
            results[reply["id"]] = reply["result"]
    assert results[1]["capabilities"]["hoverProvider"] is True
    assert results[2][1]["documentation"]["kind"] == "plaintext"
    assert results[3]["contents"]["kind"] == "markdown"
    assert "`list tables [family]`" in results[3]["contents"]["value"]
    assert results[6]["contents"] == results[3]["contents"]
    assert results[6]["range"] == {"start": at(0), "end": at(4)}
    assert results[4] is None
