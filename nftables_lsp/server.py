"""Single-session LSP server with sync, diagnostics, completion, and hover."""

import logging
from string import ascii_lowercase
from typing import BinaryIO

from .analysis import diagnostics
from .completion import complete, hover
from .documentation import preferred_markup
from .protocol import read_message, write_message

LOG = logging.getLogger(__name__)


def publish_diagnostics(output: BinaryIO, document: dict, text: str | None) -> None:
    uri = document["uri"]
    params = {"uri": uri, "diagnostics": []}
    if "version" in document:
        params["version"] = document["version"]
    if text is not None:
        params["diagnostics"] = diagnostics(text, uri)
    write_message(output, {"method": "textDocument/publishDiagnostics", "params": params})


def serve(input_stream: BinaryIO, output: BinaryIO) -> int:
    documents: dict[str, str] = {}
    initialized = False
    shutting_down = False
    hover_markup = completion_markup = "plaintext"
    while (message := read_message(input_stream)) is not None:
        method = message.get("method")
        if method is None:
            continue  # Responses to server requests are unused by this starter.
        LOG.debug("Received %s", method)
        request_id = message.get("id")
        if method == "exit":
            return 0 if shutting_down else 1

        params = message.get("params", {})
        if "id" in message:
            if shutting_down:
                reply = {"error": {"code": -32600, "message": "Server is shutting down"}}
            elif method == "initialize" and not initialized:
                initialized = True
                client = params.get("capabilities", {}).get("textDocument", {})
                hover_markup = preferred_markup(client.get("hover", {}).get("contentFormat", []))
                completion_markup = preferred_markup(
                    client.get("completion", {}).get("completionItem", {}).get("documentationFormat", [])
                )
                reply = {"result": {"capabilities": {
                    "positionEncoding": "utf-16",
                    "textDocumentSync": {"openClose": True, "change": 1},
                    "completionProvider": {"triggerCharacters": list(ascii_lowercase)},
                    "hoverProvider": True,
                }, "serverInfo": {"name": "nftables-lsp"}}}
            elif not initialized:
                reply = {"error": {"code": -32002, "message": "Server is not initialized"}}
            elif method == "shutdown":
                shutting_down = True
                reply = {"result": None}
            elif method == "textDocument/completion":
                source = documents.get(params["textDocument"]["uri"])
                reply = {"result": [] if source is None else complete(source, params["position"], completion_markup)}
            elif method == "textDocument/hover":
                source = documents.get(params["textDocument"]["uri"])
                reply = {"result": None if source is None else hover(source, params["position"], hover_markup)}
            else:
                reply = {"error": {"code": -32601, "message": f"Unknown method: {method}"}}
            write_message(output, {"id": request_id, **reply})
            continue

        if not initialized or shutting_down:
            continue
        if method == "textDocument/didOpen":
            document = params["textDocument"]
            text = document["text"]
            documents[document["uri"]] = text
            publish_diagnostics(output, document, text)
        elif method == "textDocument/didChange" and params["contentChanges"]:
            document = params["textDocument"]
            text = params["contentChanges"][-1]["text"]
            documents[document["uri"]] = text
            publish_diagnostics(output, document, text)
        elif method == "textDocument/didClose":
            document = params["textDocument"]
            documents.pop(document["uri"], None)
            publish_diagnostics(output, document, None)
    return 0 if shutting_down else 1
