# nftables language server

A Python language-server starter for native nftables ruleset files. It publishes
syntax diagnostics from the sibling `lark-nftables` parser as you edit.

With both checkouts next to each other and Python 3.10 or newer, run from this
repository:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ../lark-nftables -e '.[test]'
.venv/bin/nftables-lsp --check examples/demo.nft
NFTABLES_LSP_PYTHON="$PWD/.venv/bin/python" nvim --clean -u examples/nvim.lua examples/demo.nft
```

Delete the last closing brace in Neovim to see a syntax diagnostic. Restore it
to clear the diagnostic. Other LSP clients can launch `nftables-lsp --stdio`
for native ruleset buffers.

If an existing virtualenv has the legacy `lark-parser` package, use a fresh
environment for the `lark` 1.x dependency.

See the [development roadmap](doc/development.md) and the
[editor and debugger setup](doc/debugging.md).
