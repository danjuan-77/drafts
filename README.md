# drafts

English | [中文](README.zh.md)

drafts is a local workspace for the work that belongs to no project: questions to research, errands to run, drafts worth keeping. Each conversation with an agent gets a directory with a written summary, and hooks keep the layout and the summaries consistent. It is built for one person working in Claude Code, Codex, and Antigravity.

## Why give a conversation a directory

A session normally leaves one transcript in a store that belongs to the tool and is awkward to search later. This workspace keeps the part worth rereading: the question, the conclusion, the alternatives that were rejected, and the files that came out of it. The transcript stays where it is; the summary and the artifacts live in git.

## Requirements

- git and python3; the scripts use only the standard library
- jq, used by the hooks
- Claude Code, Codex, Antigravity, or any combination of them

## Setup

1. Clone the repository and enter it.

2. Point git at the hooks that run before every commit:

   ```bash
   git config core.hooksPath .agents/githooks
   ```

3. Start Claude Code, Codex, or Antigravity from the repository root. They read their hook configuration from `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json`, so there is nothing else to install.

The first session creates `chats/` as a second git repository that stays on this machine.

## Daily use

Start Claude Code, Codex, or Antigravity in the repository root and describe what you need. The rest happens without you handling it:

1. The SessionStart hook prints this session's id and the command that creates its directory; on a resumed session it names the directory already bound to it.
2. The agent creates `chats/YYYY-MM/MM-DD-title/` with that command, then writes `SUMMARY.md` and keeps updating it as the work goes.
3. When the turn ends, the Stop hook checks the directory and commits it to `chats/`.

Apart from stating the request, you write nothing by hand. To pick an old topic back up, resume that session; the hook names the directory it is bound to.

## Layout

```text
AGENTS.md
README.md
README.zh.md
README.i18n.yaml
.agents/
.claude/
.codex/
chats/
└── 2026-11/
    └── 11-29-example/
        ├── SUMMARY.md
        ├── assets/
        └── .scratch/
```

| Path | Contents |
|---|---|
| `chats/YYYY-MM/MM-DD-title/` | One conversation: `SUMMARY.md`, `assets/`, `.scratch/` |
| `.agents/bin/` | `new-session.sh`, `sessions.py`, and `check.py` |
| `.agents/hooks/` | The SessionStart and Stop hooks |
| `.agents/githooks/` | The pre-commit check |
| `.agents/tests/` | Tests for the layout and the hooks |

The root repository is the one that gets published; it holds the rules, the scripts, and this README. `chats/` is local only, so conversations never leave the machine.

## Rules

The layout, the summary format, and every check live in [.agents/DOCS.md](.agents/DOCS.md). The rules an agent reads at the start of each session are in [AGENTS.md](AGENTS.md). Both are written in Chinese, the language this workspace is used in.

Both README files share one structure: headings, tables, lists, and code blocks line up one to one. `README.i18n.yaml` records a hash per section to show which side has fallen behind; it comes from tooling the author keeps outside this repository, so a fork can delete it.

## Checks

```bash
python3 .agents/tests/test-layout.py
python3 .agents/bin/check.py
```
