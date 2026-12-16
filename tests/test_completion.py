import io

from nftables_lsp.completion import complete
from nftables_lsp.protocol import read_message, write_message
from nftables_lsp.server import serve


def request(source, character):
    return complete(source, {"line": 0, "character": character})


def test_keyword_completion_respects_context_and_edits():
    assert [item["label"] for item in request("ta", 2)] == ["table"]
    assert request("table inxyz other", 8) == [{
        "label": "inet",
        "kind": 14,
        "textEdit": {
            "range": {"start": {"line": 0, "character": 6}, "end": {"line": 0, "character": 11}},
            "newText": "inet",
        },
    }]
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
