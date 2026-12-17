import io
import subprocess
import sys

import pytest

from nftables_lsp.analysis import diagnostics
from nftables_lsp.protocol import read_message, write_message


@pytest.mark.parametrize("line_break", ["\n", "\r\n"])
def test_newline_after_incomplete_statement_reports_missing_input(line_break):
    prefix = "table inet demo {}" + line_break
    point = {"line": 1, "character": 11}
    diagnostic, = diagnostics(prefix + "get element" + line_break * 2, "rules.nft")
    assert diagnostic["message"] == "Incomplete statement before end of line"
    assert diagnostic["range"] == {"start": point, "end": point}
    assert diagnostics(
        prefix + "get element inet demo addresses { 192.0.2.1 }" + line_break * 2, "rules.nft"
    ) == []


def test_stdio_diagnostics_follow_unsaved_edits():
    uri = "file:///rules.nft"
    document = {"uri": uri, "languageId": "nftables", "version": 1, "text": "table inet demo {\n"}
    wire = io.BytesIO()
    for message in [
        {"id": 1, "method": "initialize", "params": {"capabilities": {}}},
        {"method": "initialized", "params": {}},
        {"method": "textDocument/didOpen", "params": {"textDocument": document}},
        {"method": "textDocument/didChange", "params": {
            "textDocument": {"uri": uri, "version": 2},
            "contentChanges": [{"text": 'table inet demo { comment "😀"; % }'}],
        }},
        {"method": "textDocument/didChange", "params": {
            "textDocument": {"uri": uri, "version": 3},
            "contentChanges": [{"text": "table inet demo {}\n"}],
        }},
        {"method": "textDocument/didClose", "params": {"textDocument": {"uri": uri}}},
        {"id": 2, "method": "shutdown"},
        {"method": "exit"},
    ]:
        write_message(wire, message)
    process = subprocess.run(
        [sys.executable, "-m", "nftables_lsp", "--stdio"],
        input=wire.getvalue(), capture_output=True, timeout=30, check=True,
    )
    replies = io.BytesIO(process.stdout)
    capabilities = read_message(replies)["result"]["capabilities"]
    assert capabilities["positionEncoding"] == "utf-16"
    assert capabilities["textDocumentSync"] == {"openClose": True, "change": 1}

    opened, broken, fixed, closed = (read_message(replies)["params"] for _ in range(4))
    assert opened["version"] == 1
    assert opened["diagnostics"][0]["range"] == {
        "start": {"line": 1, "character": 0}, "end": {"line": 1, "character": 0},
    }
    assert broken["version"] == 2
    assert broken["diagnostics"][0]["range"] == {
        "start": {"line": 0, "character": 32}, "end": {"line": 0, "character": 33},
    }
    assert fixed == {"uri": uri, "version": 3, "diagnostics": []}
    assert closed == {"uri": uri, "diagnostics": []}
    assert read_message(replies) == {"jsonrpc": "2.0", "id": 2, "result": None}
    assert read_message(replies) is None
