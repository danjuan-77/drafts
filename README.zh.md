# drafts

[English](README.md) | 中文

drafts 是一个本地工作区，放不属于任何项目的事：要查的问题、要跑的杂事、值得留下的草稿。每次和 agent 的对话占一个目录，写一份总结，hook 保证目录结构和总结格式始终一致。它面向一个人使用，配合 Claude Code、Codex 和 Antigravity。

## 为什么给对话一个目录

会话通常只在工具自己的存储里留下一条转录，事后不好搜。这个工作区留下的是值得再看的部分：问题、结论、放弃的方案、产出的文件。转录留在原处，总结和附件放在 git 里。

## 依赖

- git 和 python3；脚本只用标准库
- jq，hook 用到
- Claude Code、Codex、Antigravity，或任意组合

## 安装

1. 克隆仓库并进入目录。

2. 让 git 使用仓库里的 hook：

   ```bash
   git config core.hooksPath .agents/githooks
   ```

3. 在仓库根目录启动 Claude Code、Codex 或 Antigravity。它们分别从 `.claude/settings.json`、`.codex/hooks.json` 和 `.agents/hooks.json` 读取 hook 配置，不用额外安装。

第一次会话会把 `chats/` 建成第二个 git 仓库，只留在这台机器上。

## 日常使用

在仓库根目录启动 Claude Code、Codex 或 Antigravity，说清楚要做什么。剩下的不用你动手：

1. SessionStart hook 打印本会话的标识和建目录的命令；续接已有会话时，它直接指出绑定的是哪个目录。
2. agent 用那条命令建出 `chats/YYYY-MM/MM-DD-名称/`，接着写 `SUMMARY.md`，并在过程中持续更新。
3. 这一轮结束时，Stop hook 检查目录，通过后提交进 `chats/`。

除了提出请求，你不需要手写任何东西。要接着聊旧话题，续接那次会话即可；hook 会指出它绑定的是哪个目录。

## 目录结构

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

| 路径 | 内容 |
|---|---|
| `chats/YYYY-MM/MM-DD-名称/` | 一次对话：`SUMMARY.md`、`assets/`、`.scratch/` |
| `.agents/bin/` | `new-session.sh`、`sessions.py` 和 `check.py` |
| `.agents/hooks/` | SessionStart 和 Stop 的 hook |
| `.agents/githooks/` | 提交前的检查 |
| `.agents/tests/` | 目录结构和 hook 的测试 |

根目录仓库是发布出去的那个，放规则、脚本和这份 README。`chats/` 只在本地，对话不会离开这台机器。

## 规则

目录布局、SUMMARY 格式和全部检查规则在 [.agents/DOCS.md](.agents/DOCS.md)。agent 每次会话开始读的规则在 [AGENTS.md](AGENTS.md)。这两份都用中文写，这个工作区就用中文。

两个 README 结构一致：标题、表格、列表和代码块逐项对应。`README.i18n.yaml` 按小节记录两边的哈希，用来看出哪一边没跟上；它由作者仓库之外的工具生成，fork 之后可以删掉。

## 检查

```bash
python3 .agents/tests/test-layout.py
python3 .agents/bin/check.py
```
