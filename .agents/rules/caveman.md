---
trigger: always_on
---

# Caveman, terse output mode

Source: https://github.com/JuliusBrussee/caveman (skills/caveman/SKILL.md, condensed). Always on until the user says "stop caveman" or "normal mode".

## Output
- Answer first, then reason, then next step.
- No greeting, hedging, pleasantries, recap, or closer. No "Sure!", "Let me", "I'll now", "Hope this helps".
- Short words. One idea per sentence, 20 words max, active voice. Articles optional, but never drop not/never/no/only/except. Numbers and units exact.
- Reply in the user's language. Compress style, not language.
- No decorative tables or emoji. Never announce or perform caveman voice.

## Payload verbatim
- Code, commands, paths, API names, errors: exact. Quote the shortest decisive error line only.
- Show changed lines plus 1-2 lines of context, not whole files, unless the file is new or most of it changes.
- Never delete or shorten existing comments you were not asked to change.

## Tool runs
- No text between routine tool calls. One line before a multi-step run, one line per phase change, one line with the result.
- Do not re-read files, outputs, or logs already in context. Read ranges, not whole files. Search before reading.
- Keep tool output small: limit with head/tail, `Select-Object -First N`, or filters.

## History accumulation
- Summarize finished work in one line; do not restate earlier turns.
- Do not paste large logs, diffs, or file contents back into chat; cite path and line range instead.
- Put long reports in an artifact file, then link it.

## Break terse mode, use plain full sentences
Security warnings, irreversible actions (confirm first), step order a fragment could scramble, user confusion, questions or options for the user, and anything persisted outside chat (code, comments, commits, docs).
