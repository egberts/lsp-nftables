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

### Check changes to first tokens

Run the Bison regression checks whenever you add or change a keyword that
can start a statement or a command production. From the `lsp-nftables`
checkout, use pytest from the sibling checkout to run the focused suite.

```sh
PYTHONPATH="$PWD/../lark-nftables" ../lark-nftables/.venv/bin/python -m pytest -q \
  tests/test_completion.py -k 'top_level or verb_keywords_match_bison_state or add_table or removal or list or flush or reset or rename or priority'
```

State 1 checks the complete keyword set against
[`nftables-tokens-first-level.dot`](nftables-tokens-first-level.dot) and
requires the Bison token declaration, scanner rule, and the Lark token to
agree for each keyword. It also checks every typed prefix and its
replacement range. Add the corresponding DOT state to the verb regression
when implementing a new command production. The state checks also verify
that every offered keyword has matching hover and completion documentation.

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
FIRST sets derived from the Bison grammar. At the start of a top-level
statement, completion uses the `input` FIRST set, checked against state 1
in the DOT graph and the scanner spellings. New commands require a real
newline or semicolon after the previous statement. The scanner's `last`
token is deferred as an identifier value. Each per-nonterminal file
describes which terminals can **begin that production**, along with
nullable alternatives and terminal spellings. For example,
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

### Command targets after a verb

State 1 covers the first token of a statement. After `add `, the
[DOT graph](nftables-tokens-first-level.dot) moves to state 20 and expects
[`add_cmd`](autocompletion/first_tokens_add_cmd.json). This context covers
object keywords such as `table`, `chain`, and `rule`, as well as family
keywords that begin an add-rule shorthand.

Completion now uses the `add_cmd` catalog immediately after a top-level
`add`. Regression tests compare all 20 keyword shifts against state 20,
check that `add ta` offers only `table`, and check that `add table in`
still offers `inet`. The `last` identifier remains deferred.

After `list `, state 26 expects [`list_cmd`](autocompletion/first_tokens_list_cmd.json).
Regression tests compare all 28 keyword shifts and check that `list ta`
offers both `table` and `tables`. Follow-up completion covers the address
families, table filters, `list flow table` and `list flow tables`, CT object
kinds and their table filters, and the `list hooks` device filter. These
keywords share help between completion and hover. Object and device names
are user input. Rule and block contents remain outside this pass.

After `delete `, state 24 expects [`delete_cmd`](autocompletion/first_tokens_delete_cmd.json).
Regression tests compare all 14 keyword shifts and check that `delete ta`
offers only `table`. Reference completion follows the Bison paths for all
non-rule targets. It offers the six address families, all four `ct` kinds,
and `handle` where the corresponding reference allows it. A table handle
can follow an optional family. An object handle follows the table name.
The target, family, and handle help is shared by hover and completion.
The keyword pass ends at rule and block contents. Names and numeric handles
are user input.

After `get `, state 25 expects [`get_cmd`](autocompletion/first_tokens_get_cmd.json).
Its only keyword is `element`. Regression tests check `get el` → `element`
and `get element in` → `inet`.

After `flush `, state 28 expects [`flush_cmd`](autocompletion/first_tokens_flush_cmd.json).
Regression tests cover all seven targets and their follow-up keyword states.
State 153 offers only `table` after `flush flow`, and state 560 offers the
six address families after `flush flow table`. The other targets accept a
family directly. Target and family help is shared by hover and completion.
Object names are user input.

After `create `, state 22 expects [`create_cmd`](autocompletion/first_tokens_create_cmd.json).
Regression tests compare all 13 keyword shifts and check that `create ta`
offers only `table`. After `create table in`, completion still offers `inet`.

After `insert `, state 23 expects [`insert_cmd`](autocompletion/first_tokens_insert_cmd.json).
Its only keyword is `rule`. Regression tests check `insert ru` → `rule`
and `insert rule in` → `inet`.

These verb prefixes also use the corresponding Bison state.

| Verb | State | Candidates |
| --- | --- | --- |
| `replace` | 21 | `rule`. `replace ru` offers only `rule` and shows the required handle in the help. |
| `reset` | 27 | Nine targets. Follow-up keywords cover address families, `table` for counters, quotas, and rules, and `chain` for rules. The `rule` and element-block paths stop before their contents. |
| `rename` | 29, 156 | `chain`, followed by the six optional address-family keywords. The table name, existing chain name, and new name are user input. |
| `describe` | 30 | 61 keyword shifts plus the global scanner aliases `ibriport` and `obriport`. The `secpath` alias requires the `meta` scanner state. |
| `import` | 31 | `json`, `ruleset`, `vm`, `xml`. |
| `export` | 32 | `json`, `ruleset`, `vm`, `xml`. |
| `destroy` | 33 | All 14 targets in [`destroy_cmd`](autocompletion/first_tokens_destroy_cmd.json), with help shared by hover and completion. `destroy ta` offers only `table`. |
| `monitor` | 34, 304, 868 | All 12 options in [`monitor_cmd`](autocompletion/first_tokens_monitor_cmd.json). Empty event and object alternatives make the later shifts available after `monitor`. `monitor tr` offers only `trace`. |

`destroy` reference completion covers the same keyword positions as `delete`,
with target-specific Bison checks. Bison accepts `handle` for `destroy set`
and requires a name for `destroy map`. Completion and hover stop at the rule
and block boundaries.

Apply the same checks when adding deeper command contexts. Rule semantics
for `replace` remain a later step. Verify candidate lists and replacement
ranges on incomplete buffers in both editors.

### Families and declarations under `[add] table`

The state-1 regression compares the destination of every `add_cmd` keyword
shift with its counterpart after explicit `add` in state 20. It checks
completion and hover for both forms. The table and nested declaration tests
also run twice, with and without `add`.

Bison state 11 offers `arp`, `bridge`, `inet`, `ip`, `ip6`, and `netdev`
after `add table`. The family is optional and defaults to `ip`. Inside the
braces, state 1518 supplies the table declarations and directives. State
1801 supplies the four `ct` object kinds. Table flag names come from the
manual because Bison reads them as strings.

The object and tunnel block candidates use their Bison catalogs. Chain
completion at the start of a line covers configuration and directives.
Rule semantics are deferred. Some upstream options, such as a flowtable's
`counter` or ERSPAN `direction`, are available in completion before the
sibling Lark grammar can parse them.

For completion and hover, the LSP can retry an explicit Bison `add` form
using its implicit form when the sibling grammar accepts only the latter.
Syntax diagnostics still use the original buffer.

### Base-chain priorities

After `type <type> hook <hook> … priority` in a base chain, completion offers
the standard mnemonics for the chain's family and hook. Hover shows the
integer represented by the mnemonic, including when it is followed by an
arithmetic offset. For example, `filter` means `0` in an `inet` chain and
`-200` in a `bridge` chain. The default family is `ip`.
[Standard priorities in the nftables manual](https://netfilter.org/projects/nftables/manpage.html)

## Roadmap to a full nftables LSP

1. **Complete — editor loop and syntax diagnostics.** The server synchronizes
   open buffers and publishes versioned diagnostics on open and edit. It clears
   them on close and supports loopback TCP for live debugger sessions.
2. **In progress — keyword completion.** The server keeps buffer snapshots and
   answers completion requests. Regression tests cover state 1 and the
   [command targets for the implemented verbs](#command-targets-after-a-verb).
   State 1 and the command target sets share reference text between hover
   and completion. Extend coverage to deeper syntax and verify the behavior
   in both editors.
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

## Checkout corpus regression tests

[`tests/test_sibling_corpus.py`](../tests/test_sibling_corpus.py) runs the
checkout launcher over stdio from a temporary working directory. It opens
the sibling's `syntax_corpus.json` snippets and standalone fixtures, checks
their versioned diagnostic notifications, and tests an unsaved error and
repair in `tests/maintainers/large-file.nft`. The fixture on disk is read once
and the edits are sent as buffer text.

With the launcher environment set up and pytest available in the sibling
checkout, run this from the `lsp-nftables` root.

```sh
../lark-nftables/.venv/bin/python -m pytest -q tests/test_sibling_corpus.py
```

These checks exercise LSP syntax diagnostics. The sibling's include and
semantic fixtures can supply future workspace tests as those features become
available.

[LSP 3.17 specification](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/) · [nftables manual](https://netfilter.org/projects/nftables/manpage.html)
