"""Exercise LSP diagnostics with fixtures from the adjacent parser checkout."""

from collections.abc import Iterable
import io
import json
import os
from pathlib import Path
import subprocess

from nftables_lsp.protocol import read_message, write_message


ROOT = Path(__file__).resolve().parents[1]
PARSER_TESTS = ROOT.parent / "lark-nftables" / "tests"


def diagnostic_session(messages: Iterable[dict], cwd: Path) -> list[dict]:
    wire = io.BytesIO()
    write_message(wire, {"id": 1, "method": "initialize", "params": {"capabilities": {}}})
    write_message(wire, {"method": "initialized", "params": {}})
    for message in messages:
        write_message(wire, message)
    write_message(wire, {"id": 2, "method": "shutdown"})
    write_message(wire, {"method": "exit"})

    environment = {key: value for key, value in os.environ.items()
                   if key not in {"PYTHONPATH", "PYTHONHOME"}}
    process = subprocess.run(
        [ROOT / "tools" / "run-lsp.sh", "--stdio"], cwd=cwd, env=environment,
        input=wire.getvalue(), capture_output=True, timeout=90,
    )
    assert process.returncode == 0, process.stderr.decode(errors="replace")

    replies = io.BytesIO(process.stdout)
    assert read_message(replies)["result"]["serverInfo"]["name"] == "nftables-lsp"
    publications = []
    while (reply := read_message(replies)) is not None:
        if reply.get("id") == 2:
            assert reply["result"] is None
            assert read_message(replies) is None
            return publications
        assert reply.get("method") == "textDocument/publishDiagnostics", reply
        publications.append(reply["params"])
    raise AssertionError("Missing shutdown response")


def open_document(uri: str, text: str) -> dict:
    return {"method": "textDocument/didOpen", "params": {"textDocument": {
        "uri": uri, "languageId": "nftables", "version": 1, "text": text,
    }}}


def test_sibling_syntax_corpus_opens_without_diagnostics(tmp_path):
    snippets = json.loads((PARSER_TESTS / "syntax_corpus.json").read_text(encoding="utf-8"))
    assert snippets, "The sibling syntax corpus is empty"
    cases = [
        (f"syntax_corpus.json/{name}", (tmp_path / f"snippet-{index}.nft").as_uri(), source)
        for index, (name, source) in enumerate(sorted(snippets.items()))
    ]
    files = [PARSER_TESTS / "sample.nft"]
    for group in ("fixtures", "nft_fixtures", "maintainers"):
        fixtures = sorted((PARSER_TESTS / group).glob("*.nft"))
        assert fixtures, f"No rulesets in {PARSER_TESTS / group}"
        files.extend(fixtures)
    cases.extend(
        (str(path.relative_to(PARSER_TESTS)), path.as_uri(), path.read_text(encoding="utf-8"))
        for path in files
    )

    messages = []
    for _, uri, source in cases:
        messages.append(open_document(uri, source))
        messages.append({"method": "textDocument/didClose", "params": {"textDocument": {"uri": uri}}})

    publications = diagnostic_session(messages, tmp_path)
    assert len(publications) == 2 * len(cases)
    for index, (name, uri, _) in enumerate(cases):
        opened, closed = publications[2 * index:2 * index + 2]
        assert opened == {"uri": uri, "version": 1, "diagnostics": []}, name
        assert closed == {"uri": uri, "diagnostics": []}, name


def test_large_ruleset_diagnostics_follow_unsaved_edit_and_repair(tmp_path):
    path = PARSER_TESTS / "maintainers" / "large-file.nft"
    source = path.read_text(encoding="utf-8")
    uri = path.as_uri()
    invalid_line = source.count("\n") + 1
    publications = diagnostic_session([
        open_document(uri, source),
        {"method": "textDocument/didChange", "params": {
            "textDocument": {"uri": uri, "version": 2},
            "contentChanges": [{"text": source + "\n%\n"}],
        }},
        {"method": "textDocument/didChange", "params": {
            "textDocument": {"uri": uri, "version": 3},
            "contentChanges": [{"text": source}],
        }},
    ], tmp_path)

    opened, broken, repaired = publications
    assert opened == {"uri": uri, "version": 1, "diagnostics": []}
    assert broken["uri"] == uri
    assert broken["version"] == 2
    diagnostic, = broken["diagnostics"]
    assert diagnostic["message"] == "Unexpected input '%'"
    assert diagnostic["range"] == {
        "start": {"line": invalid_line, "character": 0},
        "end": {"line": invalid_line, "character": 1},
    }
    assert repaired == {"uri": uri, "version": 3, "diagnostics": []}
