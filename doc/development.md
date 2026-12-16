# Development roadmap

The first milestone targets native nftables command files such as `*.nft`
and `nftables.conf`. Open a buffer, edit a ruleset, and see a syntax diagnostic
change in place. The same parser entry point runs in the editor, the standalone
file check, and the debugger.

## nftables v1.1.7 syntax reference

Use the supplied upstream scanner and Bison grammar as the syntax baseline.
The Lark parser is the editor implementation. Check differences against the
reference files when a diagnostic or completion candidate looks wrong.

| Reference | Use |
| --- | --- |
| [`scanner.l`](scanner.l) | Check token spellings, aliases, and scanner start conditions. |
| [`parser_bison.y`](parser_bison.y) | Check productions, optional alternatives, and valid token sequences. |
| [First-level parser graph](nftables-tokens-first-level.dot) | Start at Bison state 1, after `input`, to check what can begin a top-level line. Follow the shifts and reductions for the context in question. |
| [Railroad chart](nftables-railroad-chart.xhtml.pdf) | Read the syntax visually and locate the relevant grammar production. |

The [completion catalog](autocompletion/first_tokens_all.json) identifies
`doc/parser_bison.y` and `doc/scanner.l` as its inputs. When comparing a
completion result with upstream, record the input prefix, Bison state or
production, and Lark terminal names so the discrepancy can become a regression
test. The two upstream source files carry their own copyright and GPLv2
notices in their headers.

## Reuse from lark-nftables

The sibling checkout's `nftables_lark.parse(text, source_name=...)` builds a
source-located AST. The server calls it with include expansion disabled and
maps the first Lark syntax error into an LSP diagnostic. A clean buffer
produces an empty diagnostics list. Diagnostics reflect the prototype grammar's
syntax coverage. The server runs entirely in Python.

| Representation | Where it fits |
| --- | --- |
| Lark parse tree (CST) | Grammar structure, parser debugging, and a starting point for context-aware completion. Check trivia coverage before using it for formatting. |
| AST and `SourceSpan` | Declarations, nesting, and source ranges for diagnostics, outline, and hover. |
| `collect_declarations()` and `precompile()` | Reuse the declaration inventory and name bindings for symbols, definitions, references, and source-located semantic diagnostics. |
| Dependency graph and data-dependence analysis (DDA) | Include invalidation needs an include graph. Impact analysis can use the sibling compiler's `analyze_dependencies()` or richer DDA once its contract is clear. |
| Lowered IR and CFG | Evaluate for specific rule-flow features, such as unreachable rules and jump/goto analysis. Inspect `analyze_control_flow()` first and trace reported results back to source. |
| Binary decision diagram (BDD) | An optional representation of Boolean functions. Consider it for a concrete predicate-analysis feature if its tests and performance justify it. If you meant BNF or the Bison grammar, the sibling's Lark grammar already supplies the starter's parser. |

The IR's maturity can be assessed when choosing flow-analysis features. Editor
diagnostics and navigation can start with source spans and bindings. Includes
and chain transfers each need explicit cycle handling before an acyclic
traversal can be assumed.

## Current status

The server advertises full document synchronization and UTF-16 positions. It
parses buffer text on open and change, publishes versioned syntax diagnostics,
and clears them on close. Both stdio and loopback TCP use the same protocol
handler. Keyword completion uses the latest open-buffer text and the Bison
catalog's literal spellings for terminal names shared with Lark. See [how to
verify completion in PyCharm](debugging.md#verify-keyword-completion-while-typing-in-pycharm).

## First completion milestone

The first keyword completion slice is implemented. It uses the current buffer
text, the caret's position, and Lark's grammar context at that position. Name
completion can build on the same handler once symbol binding is available in
buffers.

The [completion catalog](autocompletion/README-first_tokens.md) contains
FIRST sets derived from the Bison grammar. Each per-nonterminal file describes
which terminals can **begin that production**, along with nullable alternatives
and terminal spellings. For example,
[`chain_policy`](autocompletion/first_tokens_chain_policy.json) contributes
`accept` and `drop`, while
[`family_spec`](autocompletion/first_tokens_family_spec.json) contributes the
family keywords and can be empty. The parser state after `table ` also
permits an identifier. Use the state to decide which catalog entries apply.

1. **Keep the current buffer.** Store text and version keyed by URI on
   `didOpen` and `didChange`. Remove the snapshot on `didClose`. A
   `textDocument/completion` request carries the URI and caret position, so
   look up the open buffer. Retain full synchronization for this milestone.
2. **Find the grammar context.** Convert the UTF-16 caret position to a
   source offset. Identify the word being typed and parse through the text
   before that word. The implementation uses the sibling's Lark LALR parser
   with `parse_interactive()` and `accepts()`, then looks up the accepted
   terminal names in `first_tokens_all.json`. Later coverage work can map
   terminals explicitly where Bison and Lark differ, such as Bison `STRING`
   and Lark `IDENT` in name positions. Track the grammar/scanner revision and
   test cases where the two parsers differ. An earlier parse error yields an
   empty list until recovery is available.
3. **Return keyword edits.** Load a catalog once and select literal spellings
   allowed in the current context. Filter by the typed prefix and deduplicate.
   Skip layout, recovery, end-of-input, and generic value placeholders. Leave
   comments and quoted strings alone in the first version. Return
   `CompletionItem` values with a `textEdit` covering the current token so
   accepting an item replaces the partial word and preserves surrounding text.
4. **Wire up and test the request.** The server advertises
   `completionProvider` with lowercase letters as trigger characters.
   Replay initialize, open, an unsaved edit, and a completion request.
   Verify the returned labels and edit ranges before testing in PyCharm and
   Neovim.

| Buffer at the caret | First acceptance check |
| --- | --- |
| `ta▏` at the start of a file | Offer `table`, with an edit that replaces `ta`. |
| `table in▏` | Offer `inet`. |
| `policy d▏` inside a chain after its base-chain declaration | Offer `drop`, and exclude unrelated keywords. |
| `# ta▏` or a caret inside a quoted comment | Return no keyword items. |
| A partial token following a non-BMP character on the same line | Replace the intended token using UTF-16 coordinates. |
| An unsaved edit, then a new completion request | Compute candidates from the newest buffer version. |

[Lark interactive parser](https://lark-parser.readthedocs.io/en/stable/classes.html#interactiveparser) · [LSP completion](https://github.com/microsoft/language-server-protocol/blob/gh-pages/_specifications/lsp/3.17/language/completion.md)

## Roadmap to a full nftables LSP

1. **Run the editor loop.** Use full document sync over stdio and publish
   versioned syntax diagnostics on open and edit. Clear them on close. Verify
   that an unsaved missing brace is flagged and that restoring it clears the
   error. Use the loopback transport for live debugger sessions. This is the
   milestone implemented by the starter.
2. **Check keyword completion in both editors.** The server now keeps buffer
   snapshots and answers completion requests. Verify candidate quality and
   replacement ranges on incomplete input in PyCharm and Neovim.
3. **Keep analysis usable during edits.** Retain successful ASTs by document
   version, debounce expensive analysis, and discard superseded results.
   Add recovery at tested statement or block boundaries so a broken line can
   coexist with usable symbols elsewhere in the buffer. Cover empty buffers,
   line endings, and multiple files. Measure latency on representative
   rulesets before choosing an incremental parse strategy.
4. **Add document symbols and navigation.** Start with table, chain, set, map,
   and named-object outlines. Use a declaration span for the symbol's full range
   and the identifier span for its selection range. Reuse bindings for
   definitions and references, including chain targets, named sets and maps,
   and `define` variables. Test same-name declarations in different tables or
   families and unresolved or ambiguous names. Use the same bindings for
   scoped name completion and hover text.
5. **Support includes and workspace analysis.** Make include roots explicit in
   workspace settings and match nftables search and glob semantics. Give open
   buffers precedence over disk. Track includes by normalized URI, attribute
   diagnostics to the actual source file, and invalidate dependents on edits,
   file changes, and include-root changes. Bound traversal and cover missing
   files, cycles, glob ordering, and files outside configured roots.
6. **Add semantic checks and editing features.** Bring in source-located
   datatype and context checks. Add code actions for diagnostics with reliable
   fixes, and rename after references and source ranges are dependable. Add
   semantic highlighting as the client and token model support it. Require
   trivia preservation and round-trip tests before adding formatting.
   Evaluate CFG and data-dependence analysis for specific findings.
7. **Verify and release.** Keep transcript tests for each advertised capability,
   check PyCharm and Neovim, and measure startup and edit-to-diagnostic
   latency. Keep comparisons with a reference nftables version in an explicit
   test harness outside the editor handlers. For a standalone release, bundle
   the server, parser, grammar, completion data, and runtime dependencies.
   Verify the artifact from an unrelated working directory with the source
   checkouts absent. Keep the checkout launcher for development.

Use the sibling repository's grammar corpus as a source of cases. Keep a small
LSP suite here for lifecycle, unsaved edits, source positions, and transport.
Document whether each diagnostic comes from the grammar, source analysis, or
an optional external reference check.

[LSP 3.17 specification](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/) · [nftables manual](https://netfilter.org/projects/nftables/manpage.html)
