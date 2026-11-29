# 讨论区

这里是讨论区/草稿区，用来处理不属于具体项目的杂事，不是开发项目。全局指令里面向开发项目的流程（`docs/task/`、`docs/session/`、`上班`/`下班`）在这里不适用；沟通方式、安全边界和工具偏好照常按全局指令执行。

## 常驻规则

- **每次对话一个会话目录**：`chats/YYYY-MM/MM-DD-<会话名称>/`，名称用中文，不超过 10 个字，里面有 `SUMMARY.md`、`assets/`、`.scratch/`。收到第一个实质请求后，运行 SessionStart 提示的 `new-session.sh` 命令建目录并绑定本会话；续接时传入完整会话路径，旧的日期目录名也能解析到新路径。
- **新文件放置**：附件和要保留的产出放会话的 `assets/`，临时文件放会话的 `.scratch/`；跨会话维护和验证使用根目录 `.scratch/`。根目录只放 `AGENTS.md`、README、`chats/` 和隐藏条目；所有 `.scratch/` 都不提交。
- **SUMMARY.md 按[文档规范](.agents/DOCS.md)写**：结论有变化就更新；问题解决后把状态改成「已完成」。
- **上次没收尾的会话**：SessionStart 会把它们列出来。回到原会话续接，或者把状态标成「搁置」；不要在新会话里替它补总结。
- **git 只在本地留档，主分支 `main`**：会话目录由 Stop hook 在检查通过后自动提交。改了 `AGENTS.md`、`.agents/` 或 hooks 配置，验证后手动提交（Conventional Commits）。push 前必须先确认。
- **两个仓库，只共享骨架**：根目录是骨架仓库，只跟踪 `AGENTS.md`、README、`.agents/`、`.claude/`、`.codex/`、`.gitignore`，可以推到远端；`chats/` 是自己的本地仓库，不入骨架、不推送，对话内容只留在本机。Stop hook 只把会话提交进 `chats/`。
- **README 中英两版**：`README.md` 是英文，`README.zh.md` 是中文，两者结构一致，改一边就在同一个提交里改另一边。
- **同时开多个对话不用 worktree**：每个会话只写自己的目录；`AGENTS.md` 和 `.agents/` 同一时间只在一个会话里改。

## 自动化

hooks、脚本和检查规则见 [.agents/DOCS.md](.agents/DOCS.md)。新机器 clone 骨架仓库后运行一次 `git config core.hooksPath .agents/githooks`；`chats/` 的本地仓库由 `new-session.sh` 和 SessionStart 自动初始化，不用手动建。
