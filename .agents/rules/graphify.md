---
trigger: always_on
---

# Graphify first, code map before file reads

The code graph lives in `graphify-out/graph.json` (built by `graphify update .`, AST only, no LLM).

## Before reading or grepping code
- For structure questions ("where is X handled", "who calls X", "what connects A and B"), run the graph first:
  - `graphify query "<question>" --budget 5248`
  - `graphify explain "<symbol>"`
  - `graphify path "<A>" "<B>"`
- Use the `src=<file> loc=L<line>` in the output to read only that line range. Do not open whole files.
- Always pass `--budget 5248` to `graphify query` so results are not truncated.
- Broad queries can still print the full result (about 26k tokens for 169 nodes). Prefer a specific symbol name in the query, and use `graphify explain` for a single node.
- For exact structural search or bulk rewrite, use `ast-grep run -p '<pattern>' -l <lang> <path>` instead of text grep.
- Fall back to plain search only when the graph has no match.

## Keep the graph fresh
- After a large edit (new functions, moved code, new files), run `graphify update .` before the next structure query.
- If `graphify-out/graph.json` is missing, run `graphify update .` first.
- Ignore nodes whose `src` is under `vendor/`; they are third-party library code.
