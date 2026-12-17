# nftables language server

Get syntax diagnostics and keyword completion in native nftables rulesets.
The server runs directly from the `lsp-nftables` and `lark-nftables` checkouts.

## One-time setup

Keep both checkouts side by side and run these commands from the
`lsp-nftables` checkout. You need Python 3.10 or newer and `realpath`.

```sh
python3 -m venv .venv/lsp
.venv/lsp/bin/pip install 'lark>=1.1,<2'
mkdir -p "$HOME/bin"
ln -s "$PWD/tools/run-lsp.sh" "$HOME/bin/nftables-lsp"
"$HOME/bin/nftables-lsp" --help
```

If you already have `.venv/lsp` with Lark 1.x and the symlink, start with your
editor below. Restart the LSP process after editing either checkout to pick up
the changes.

For the examples below, replace `/home/you/bin/nftables-lsp` with the full
path under your home directory. Editors normally launch the server in
`--stdio` mode, which uses no TCP port.

## Neovim 0.11+

Run from the checkout root.

```sh
PATH="$HOME/bin:$PATH" nvim --clean -u examples/nvim.lua examples/demo.nft
```

Run `:checkhealth vim.lsp` to see the attached server. In Insert mode use
**Ctrl-X Ctrl-O** to request completion. To enable the server in your regular
config, load [`examples/nvim.lua`](examples/nvim.lua) from `init.lua` and
include `$HOME/bin` on Neovim's PATH. [Neovim LSP help](https://neovim.io/doc/user/lsp)

## PyCharm and other JetBrains IDEs

Install **LSP4IJ** and add a user-defined language server in its **Language
Servers** settings. Open a `.nft` file inside the project after saving these
settings.

| Setting | Value |
| --- | --- |
| Command | `/home/you/bin/nftables-lsp --stdio` |
| Transport | **STDIO** |
| Mappings → File name pattern | `*.nft` |
| Language ID | `nftables` |
| Environment | Leave empty |

With **Show suggestions as you type** enabled, type `table in` in a new
`.nft` file to see `inet`. The [PyCharm breakpoint guide](doc/debugging.md#pycharm-only-breakpoint-test-over-tcp)
covers running under the debugger on port `2087`.
[LSP4IJ configuration](https://github.com/redhat-developer/lsp4ij/blob/main/docs/UserDefinedLanguageServer.md)

## VS Code

Install **Generic LSP Client (v2)** (`zsol.vscode-glspc`). Run **Preferences:
Open Workspace Settings (JSON)** from the Command Palette and add:

```json
{
  "files.associations": { "*.nft": "plaintext" },
  "glspc.server.command": "/home/you/bin/nftables-lsp",
  "glspc.server.commandArguments": ["--stdio"],
  "glspc.server.languageId": ["plaintext"]
}
```

Reload the window and open a `.nft` file. These settings apply the server to
Plain Text buffers in this workspace. See **Output → Generic LSP Client** for
launch errors. [Extension settings](https://marketplace.visualstudio.com/items?itemName=zsol.vscode-glspc)

## Helix

Add this to `~/.config/helix/languages.toml`, then run `hx --health nftables`
and open a `.nft` file with `hx`.

```toml
[language-server.nftables-lsp]
command = "/home/you/bin/nftables-lsp"
args = ["--stdio"]

[[language]]
name = "nftables"
scope = "source.nftables"
file-types = ["nft", { glob = "nftables.conf" }]
comment-token = "#"
language-servers = ["nftables-lsp"]
```

[Helix language configuration](https://docs.helix-editor.com/languages.html)

## Emacs with Eglot

Add this to your Emacs init file and evaluate it or restart Emacs. Visit a
`.nft` file and run `M-x eglot`. Use `M-x completion-at-point` to request
completion.

```elisp
(require 'eglot)
(define-derived-mode nftables-mode prog-mode "nftables")
(add-to-list 'auto-mode-alist '("\\.nft\\'" . nftables-mode))
(add-to-list 'eglot-server-programs
             `((nftables-mode :language-id "nftables")
               . (,(expand-file-name "~/bin/nftables-lsp") "--stdio")))
```

[Eglot server configuration](https://www.gnu.org/software/emacs/manual/html_node/eglot/User_002dspecific-configuration.html)

## Check that it works

In a new `.nft` file, type `table in` and request completion. Accept `inet`,
finish the line as `table inet demo {}`, then remove the final `}` to see a
syntax diagnostic. Restore the brace to clear it.

To check a file outside the editor, run
`"$HOME/bin/nftables-lsp" --check path/to/ruleset.nft`.

See the [debugging guide](doc/debugging.md) and the
[development roadmap](doc/development.md).
