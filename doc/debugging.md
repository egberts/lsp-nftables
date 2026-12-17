# Run and debug the language server

## Run from the source checkouts

Keep `lsp-nftables` and `lark-nftables` next to each other. The
[source launcher](../tools/run-lsp.sh) uses the `.venv/lsp` environment,
which needs Lark 1.x. It loads both checkouts directly. Restart the server
after changing source to pick up edits.

From the `lsp-nftables` checkout root, create the symlink once.

```sh
mkdir -p "$HOME/bin"
ln -s "$PWD/tools/run-lsp.sh" "$HOME/bin/nftables-lsp"
```

The launcher resolves the symlink back to the checkout, so it works from
any working directory. Start the TCP server for the debug client with this
command.

```sh
"$HOME/bin/nftables-lsp" --tcp 2087 --verbose
```

Wait for `Listening on 127.0.0.1:2087`. To use a PyCharm breakpoint, start the
same launcher through **Debug** using the configuration below. For an editor
that starts its own server, use `"$HOME/bin/nftables-lsp" --stdio`. STDIO
communicates through the editor's subprocess streams and uses no TCP port.

## Neovim and other LSP clients

The [Neovim example](../examples/nvim.lua) uses Neovim 0.11 or newer and its
built-in LSP client. It recognizes `.nft` and `nftables.conf`. The example
starts one client per detected Git root, with the file's directory as the
fallback. For regular use, load the Lua example from `init.lua` and include
`$HOME/bin` on your editor's PATH so it can find `nftables-lsp`.

For the standalone example, pass both `--clean` and `-u examples/nvim.lua`.
Using `-u` alone can still load syntax scripts from your user runtime. An
`E117` for `nftables#syntax#push` means the loaded syntax script could not
resolve that function. In your regular Neovim session, use
`:echo nvim_get_runtime_file('autoload/nftables/syntax.vim', v:true)` to check
whether Neovim can find the companion autoload file.

For another editor, set the server command to the absolute path to
`~/bin/nftables-lsp` with argument `--stdio`, use the `nftables`
language ID, and associate native ruleset files with that configuration.
The server advertises full synchronization and UTF-16 positions. LSP messages
use stdin and stdout in this mode. Send console logs to stderr and use
`--verbose` to trace incoming methods.

In Neovim, open `examples/demo.nft` and run `:checkhealth vim.lsp` to check
attachment. Try `:lua vim.diagnostic.open_float()` with the cursor on a flagged
line to see the message. [Neovim LSP documentation](https://neovim.io/doc/user/lsp.html)

## PyCharm as the LSP editor

Install JetBrains' **LSP Connection Manager** plugin if it is available for
your PyCharm build. Open **Settings → Languages & Frameworks → Language
Servers**, add a server named `nftables-lsp`, and use these settings.

| Setting | Value |
| --- | --- |
| Communication channel | stdio |
| Executable path | Absolute path to `~/bin/nftables-lsp` |
| Arguments | `--stdio` |
| File name patterns | `*.nft` |

Open `examples/demo.nft` in PyCharm, delete the final closing brace, and look
for an **Unexpected end of ruleset** diagnostic. Undo the edit and check that
the diagnostic clears. PyCharm starts the server when it opens a matching file.
For **LSP4IJ**, add a **User-defined language server** with **Transport** set
to **STDIO**. In **Command**, enter the full path to the symlink followed by
`--stdio`, for example `/home/wolfe/bin/nftables-lsp --stdio`. Add `*.nft`
as a **File name pattern** on the **Mappings** tab, with language ID
`nftables`. Leave **Environment** empty.

[JetBrains LSP Connection Manager](https://www.jetbrains.com/ides/whatsnew/2026-3/) · [JetBrains language server settings](https://www.jetbrains.com/help/idea/language-servers.html) · [LSP4IJ setup](https://github.com/redhat-developer/lsp4ij/blob/main/docs/UserDefinedLanguageServer.md)

## PyCharm-only breakpoint test over TCP

Use a local PyCharm project. You can connect with **LSP Connection Manager**
if it offers **Socket**, or with **LSP4IJ** over STDIO using `socat`.

### Start the source launcher under the PyCharm debugger

1. Open this repository in PyCharm and select `.venv/lsp/bin/python` as the
   project interpreter. Close `examples/demo.nft` if it is already open.
2. Select the shared [**nftables-lsp (TCP)** run configuration](../.run/nftables-lsp-tcp.run.xml)
   and click **Debug**. It launches `tools/run-lsp.py --tcp 2087 --verbose`
   from the project root using the project interpreter.
3. Wait for `Listening on 127.0.0.1:2087` in the Debug console before opening
   the ruleset in the editor.

### Connect the PyCharm editor

**LSP Connection Manager**

In **Settings → Languages & Frameworks → Language Servers**, click **+** and
enter the values below. Disable any existing stdio mapping for `*.nft` while
running this test.

| Setting | Value |
| --- | --- |
| Name | `nftables-lsp debug` |
| Communication channel | **Socket** |
| Executable path | Leave empty |
| Arguments | `--socket=2087` |
| File name patterns | `*.nft` |

The empty executable path tells PyCharm to connect to the running process.
`--socket=2087` selects the port on the editor side. The server launch uses
`--tcp 2087`. Apply the settings and open `examples/demo.nft` in the project.
The Debug console should show `Received textDocument/didOpen`.
[JetBrains socket settings](https://www.jetbrains.com/help/idea/language-servers.html#connect-over-a-socket)

**LSP4IJ**

With `socat` installed, use a **User-defined language server** with
**Transport** set to **STDIO**. Put this in **Command**.

```sh
/usr/bin/socat STDIO TCP4:127.0.0.1:2087
```

Use the path reported by `command -v socat` if it differs. Add `*.nft` in
**Mappings → File name patterns** with language ID `nftables`. Leave
**Environment** empty. This command relays the editor's stdio to the server
running under the debugger. Enable only this mapping for `*.nft`, apply it
after the listener starts, and then open `examples/demo.nft`.
[socat address reference](https://manpages.debian.org/experimental/socat/socat.1.en.html)

### Verify the LSP4IJ connection

1. In PyCharm, open the **LSP Consoles** tool window and select the server that
   runs `socat`. Open **Traces** and click **Enable trace** if needed. The
   instance shows `[stdio]` because LSP4IJ talks to `socat` through stdio.
2. Open `demo.nft` and make an unsaved edit. In the LSP console, expand
   `textDocument/didOpen` and `textDocument/didChange`. Check that the
   document URI ends in `/examples/demo.nft`, the version advances, and
   `contentChanges` carries the edited text. The debugger's console should
   show `Received textDocument/didChange` as well. When you see these messages
   in the TCP debug process, the editor is reaching port `2087`.
3. For a separate socket check on Linux, run this in PyCharm's Terminal.

   ```sh
   ss -tnp state established '( sport = :2087 or dport = :2087 )'
   ```

   Look for an established localhost connection using port `2087`. The LSP
   console should also show the server's `textDocument/publishDiagnostics`
   notification after an edit.

To verify the server's capabilities, expand the `initialize` response. It
includes `textDocumentSync` and `completionProvider`.
[LSP4IJ console guide](https://github.com/redhat-developer/lsp4ij/blob/main/docs/UserGuide.md#lsp-console)

### Verify keyword completion while typing in PyCharm

1. Restart **nftables-lsp (TCP)** under **Debug** to load the current source.
   Wait for `Listening on 127.0.0.1:2087`. Reconnect LSP4IJ with the
   `socat` command above. You can also run LSP4IJ directly in STDIO mode
   with the [checkout symlink](#run-from-the-source-checkouts).
2. In **Settings → Editor → General → Code Completion → Popup**, enable
   **Show suggestions as you type**.
3. Open a new `.nft` file inside the project and type `table in` on the
   first line. Choose `inet` from the popup and confirm the line reads
   `table inet`.
4. In **LSP Consoles → Traces**, expand the latest `initialize` response
   and check that `completionProvider.triggerCharacters` includes `i` and
   `n`. Look for an automatic `textDocument/completion` request and an
   `inet` item in its response. The editor may reuse the suggestions from
   `table i` and narrow them as you type `n`. If the trace has an old
   `initialize` response, restart the LSP4IJ session after starting the
   source server.

Use a clean buffer for this check. An earlier syntax error can prevent the
server from determining the context at the caret.
[PyCharm basic completion](https://www.jetbrains.com/help/pycharm/auto-completing-code.html)

### Verify keyword hover

After restarting the checkout server and reconnecting the editor, put the
caret on `tables` in `list tables inet`. In PyCharm, press **Ctrl+Q** for
**Quick Documentation**. In Neovim, press **K** in Normal mode. The popup
shows `list tables [family]`, a short description, and a link to the nftables
manual. Complete `list ta` and select `tables` in the completion list to see
the same help. In LSP4IJ's **Traces** tab, the `initialize` response should
include `hoverProvider: true`. Invoke **Quick Documentation** and look for
a `textDocument/hover` request and a response containing `list tables [family]`.
Try this on the first line of a clean `.nft` buffer. The server returns hover
help only for keywords with a documentation entry in that context, and an
earlier syntax error can prevent it from recognizing the context.
You can return to the first character of a documented keyword after editing
farther down the buffer. Hover uses the current caret position and the text
before the keyword to find its context.

In a buffer starting with `table inet demo {}`, invoke Quick Documentation
on the first `t`. The trace should show `textDocument/hover` at zero-based
position `(0, 0)` with help containing `table [family] <name> { … }`.

For `get`, try `get element inet demo addresses { 192.0.2.1 }` on the first
line. Quick Documentation on `get` or `element` shows the same syntax and
manual link as selecting `element` in the completion popup after `get el`.

### Trigger the breakpoint and check the diagnostic

1. Set a breakpoint on `tree = parse_tree(...)` inside `parse()` in the
   sibling checkout's `nftables_lark/parser.py`. You can also break on the
   `parse()` call in this project's `nftables_lsp/analysis.py` and choose
   **Step Into**.
2. In PyCharm, replace the final `}` in `examples/demo.nft` with `%` without
   saving. The Debug console should show `Received textDocument/didChange`,
   and the debugger should stop in the parser. Inspect `text` to see the
   edited buffer.
3. Click **Resume**. PyCharm should flag the `%` with
   `Unexpected input '%'`. Restore the `}` and resume again when the
   breakpoint hits. The diagnostic should clear.
4. To repeat the test, stop the debug session, restart **nftables-lsp (TCP)**
   under **Debug**, wait for the listener message, and reopen `demo.nft`.

## Live breakpoints in PyCharm

1. Use the same [source launcher configuration](#start-the-source-launcher-under-the-pycharm-debugger)
   in PyCharm.
2. Click **Debug** and wait for `Listening on 127.0.0.1:2087` in PyCharm's
   Debug console. Then run this from the repository root in a terminal.

   ```sh
   NFTABLES_LSP_DEBUG_PORT=2087 nvim --clean -u examples/nvim.lua examples/demo.nft
   ```

   To run the same test with your own `~/.vim` syntax and autoload files,
   use this command for the Neovim session.

   ```sh
   NFTABLES_LSP_DEBUG_PORT=2087 nvim --clean -u examples/nvim.lua \
     --cmd 'lua vim.opt.runtimepath:prepend(vim.fn.expand("~/.vim"))' \
     examples/demo.nft
   ```

   This adds `~/.vim` before the buffer opens so Neovim can find both
   `syntax/nftables.vim` and `autoload/nftables/syntax.vim` there.

3. In Neovim, run these commands from the `demo.nft` buffer.

   ```vim
   :filter /nftables/ scriptnames
   :echo $NFTABLES_LSP_DEBUG_PORT
   :lua print(#vim.lsp.get_clients({bufnr = 0, name = "nftables-lsp"}))
   ```

   With the custom runtime, `scriptnames` should list
   `~/.vim/syntax/nftables.vim` and `~/.vim/autoload/nftables/syntax.vim`.
   The autoload file appears once the syntax script calls a function from it.
   The next two commands should print `2087` and `1` once the LSP is attached.
   PyCharm's Debug console should show `Received textDocument/didOpen` after
   the buffer opens.
4. In PyCharm, set a breakpoint inside `parse()` in the sibling checkout's
   `nftables_lark/parser.py`, on the call to `parse_tree()`. You can also
   break on the call to `parse()` in this project's `nftables_lsp/analysis.py`
   and use **Step Into** to enter the parser.
5. Delete the last closing brace in Neovim without saving. PyCharm should log
   `Received textDocument/didChange` and stop at the breakpoint. Inspect
   `text` in the parser frame or `source` in the LSP frame to confirm it
   contains the unsaved edit. Resume execution and expect an
   `Unexpected end of ruleset` diagnostic in Neovim. Restore the brace and
   resume again to clear it. Close Neovim to shut down the session. Restart
   the PyCharm configuration before connecting another client.

The debug listener binds to loopback and serves one editor connection. LSP
traffic goes over the socket, so ordinary console output and debugger evaluation
are available during that run. The editor must support connecting to a TCP
server for this workflow.
[PyCharm Python run/debug configuration](https://www.jetbrains.com/help/pycharm/run-debug-configuration-python.html)

## Reproduce parser behavior without an editor

From the repository root, run `"$HOME/bin/nftables-lsp" --check examples/demo.nft`.
For breakpoints, duplicate the PyCharm configuration and replace its parameters
with `--check examples/demo.nft`. This mode prints errors in
`file:line:column` form and exits with 0 for clean syntax, 1 for a syntax
diagnostic, or 2 for a file or input error. The printed line and UTF-16 column
are one-based.
