# 项目概述

当前目录是一个讨论区/草稿区，用来处理不属于具体项目的杂事。它不是开发项目。

## 与全局工作流的关系

全局指令里面向开发项目的流程在这里**不适用**：不建 `docs/task/`、`docs/session/`、`docs/analysis/`，也不搞 `上班`/`下班` 这套交接流程。沟通方式、安全边界、工具偏好仍按全局指令执行。

用 git 做本地留档，主分支是 `main`。每个会话结束后提交一次，message 写 `docs(session): <会话名称>`。`agent_scratch/` 不提交；push 前必须先确认。

## 会话目录

每次对话对应根目录下的一个会话目录 `YYYY-MM-DD-<会话名称>`，名称用中文，简洁明了，不超过 10 个字：

```
YYYY-MM-DD-<会话名称>/
├── SUMMARY.md       # 对话总结
├── assets/          # 附件：用户给的文件、需要保留的产出
└── agent_scratch/   # agent 的临时脚本、中间文件、预览图
```

- 收到第一个实质请求后就运行 `.agents/bin/new-session.sh <会话名称>`，它会建好上面的结构和 SUMMARY.md 模板（重复运行不会覆盖）。
- 续接同一个话题时（resume、同日追问）沿用原有目录，不另建新目录。
- SUMMARY.md 要把所有「（待填写）」替换成实际内容；结论有变化就更新。没有产出的会话也要写总结。
- 根目录只放 `AGENTS.md`、隐藏配置目录和会话目录。任何新文件都放进当前会话目录。

## 自动化

- `.agents/hooks/session-hook.sh`：在 `.claude/settings.json` 和 `.codex/hooks.json` 中注册。
  - SessionStart：注入今天的日期、最近 5 个会话目录，并提醒建目录。
  - Stop：如果本次会话还没写完 SUMMARY.md，或者在根目录新增了杂项，就提示一次让 agent 补上（`stop_hook_active` 保证不会死循环）。
- `.agents/bin/new-session.sh <会话名称>`：创建会话目录骨架。
