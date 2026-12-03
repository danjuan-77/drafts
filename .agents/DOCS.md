# 文档规范

这份文档规定讨论区的文档分工、SUMMARY.md 格式、写作规则和检查规则。规则只写在这里，`check.py` 按这里执行，它报错时给出的规则编号（如 F1）对应下文的规则表。

## 文档分工

每条信息只写在一处，其他地方放链接。

| 文档 | 写什么 | 不写什么 |
|---|---|---|
| `README.md`、`README.zh.md` | 中文和英文两版总览：用途、安装、日常用法、目录结构 | 格式细节、检查规则 |
| `AGENTS.md` | 每次会话都要遵守的规则，每条 1–3 行，附链接 | 格式细节、脚本行为、举例 |
| `.agents/DOCS.md`（本文件） | 文档格式、写作规则、检查规则 | 某次会话的具体内容 |
| 脚本头部注释 | 脚本怎么用、做什么 | 规则本身（链接本文件） |
| `SUMMARY.md` | 这次会话的结论、背景和产出 | 推理过程、附件内容的复制 |
| 会话的 `assets/` | 用户给的文件、需要保留的产出 | 临时文件（放会话的 `.scratch/`） |
| 根目录 `.scratch/` | 跨会话维护、迁移和验证的临时文件 | 会话附件和要保留的产出 |

会话路径为 `chats/YYYY-MM/MM-DD-<名称>/`，日期由月目录和会话目录共同组成，SUMMARY 正文不重复。会话里保留 `assets/` 和 `.scratch/`；根目录也有 `.scratch/`，Git 在任意层级忽略它。不建索引文件：目录名和状态行就是索引，汇总交给 `check.py`。

新建：`.agents/bin/new-session.sh <名称> <工具:会话标识>`。续接：传入 `chats/YYYY-MM/MM-DD-<名称>`；已迁移的 `YYYY-MM-DD-<名称>` 旧参数也解析到同一个会话。路径必须位于本仓库的 `chats/` 下，拒绝越界路径和无效日期。

## SUMMARY.md 格式

```markdown
# <会话名称>

状态：进行中
类型：决策

## 结论
## 背景
## 备选方案
## 产出
## 待跟进
```

- 状态（F1）：只能是 `进行中`、`已完成`、`搁置 — <一句话原因>` 三者之一。问题解决后改为已完成，放弃或暂停改为搁置。
- 类型（F1）：只能是 问答、调研、决策、排障、产出 之一。
- 必填章节（F2）：第一个章节必须是 `## 结论`。`## 背景`、`## 产出`、`## 待跟进` 也必须有，没有内容就写「无」。
- 按类型增加的章节（F2）：

| 类型 | 增加的章节 | 写什么 |
|---|---|---|
| 决策 | `## 备选方案` | 每个没选的方案写一段，说明为什么没选 |
| 排障 | `## 根因` | 现象、原因、处理办法；原因没确认就明确写出来 |
| 调研 | `## 来源` | 链接列表，每条用一句话说明用途 |

问答和产出两类不加章节。自定义章节可以放在必填章节之间。

## 写作规则

- 结论先行：`## 结论` 用一段话（不超过 300 字）说清问了什么、答案或决定是什么，30 秒能读完。
- 写结果，不写过程：不记录推理过程、试错步骤和被否掉的局部写法，只保留结论和必要的证据。
- 只写当前状态：结论变了就直接改结论，不在文末追加「更新：」。历史由 git 保留。
- 附件用相对链接，比如 `[报告](assets/report.xlsx)`，不把附件内容抄进 SUMMARY。
- 一段只讲一件事，少用加粗。加粗只留给会改变做法的那一句。
- 不写会过时的状态标注，比如「已完成！」「以后再做」。状态只写在状态行，后续事项写进待跟进。

## 自动化与检查

### 仓库结构

根目录是**骨架仓库**，只跟踪 `AGENTS.md`、`README.md`、`README.zh.md`、`README.i18n.yaml`、`.agents/`、`.claude/`、`.codex/`、`.gitignore`，可以推到远端；`chats/` 是**本地仓库**（`chats/.git`），不随骨架分发，对话内容只留在本机。两个仓库各自独立提交：骨架改动手动提交，会话目录由 Stop hook 自动提交进 `chats/`。`chats/` 写进根仓库的 `.gitignore`，脚本也会跳过隐藏条目；新机器 clone 骨架后，`sessions.py prepare` 和 `new-session.sh` 会自动 `git init` 出本地 `chats/` 仓库并配好 `.gitignore` 和 hooks 路径。

### 脚本与 hooks

| 文件 | 作用 |
|---|---|
| `.agents/bin/new-session.sh` | 建会话目录，写 SUMMARY 模板，把会话标识写入 `.session` |
| `.agents/bin/sessions.py` | 统一解析路径、日期、创建、绑定查找；prepare 补齐空目录，必要时初始化本地 `chats/` 仓库 |
| `.agents/tests/test-layout.py` | 在根目录 `.scratch/` 的隔离双仓库里验证目录与 hooks；运行后清理测试夹具 |
| `.agents/bin/check.py` | 按下面的规则表检查，只报告，不改文件；从哪个仓库运行就查哪个仓库的暂存区；`--changed-since <标记文件>` 列出之后新增的根目录条目 |
| `.agents/hooks/session-hook.sh` | Claude Code（`.claude/settings.json`）、Codex（`.codex/hooks.json`）和 Antigravity（`.agents/hooks.json`）共用的 hook 脚本 |
| `.agents/githooks/pre-commit` | git 提交前检查；两个仓库都指向它（根仓库 `.agents/githooks`，`chats/` 用 `../.agents/githooks`） |

### 什么时候检查

| 时机 | 检查范围 | 结果 |
|---|---|---|
| SessionStart | 整个讨论区 | 先补齐空的 `assets/`、`.scratch/`，再报告问题、未完成会话和改动；保留正文及绑定 |
| Stop（每轮结束） | 本会话绑定的目录，以及本会话在根目录新增的条目（`check.py --changed-since`，白名单同 R1） | 不通过就让 agent 补一次；通过就把会话目录提交进 `chats/` 仓库 |
| git pre-commit | 本次暂存涉及的会话目录（`chats/` 仓库）或根目录条目（骨架仓库），加上 `git diff --cached --check` | 不通过就拒绝提交 |
| 手动运行 `python3 .agents/bin/check.py [会话目录…]` | 不带参数时检查全部 | 和 SessionStart 相同 |

### 规则

| 编号 | 级别 | 规则 |
|---|---|---|
| D1 | 错误 | 会话路径是 `chats/YYYY-MM/MM-DD-<名称>`，日期有效且两层月份一致，名称不超过 10 个字，目录里有 `SUMMARY.md`、`assets/`、`.scratch/` |
| F1 | 错误 | 第 1 行是 `# <标题>`，第 2、5 行是空行，第 3 行状态、第 4 行类型取值合法，且全文各只出现一次 |
| F2 | 错误 | 章节符合上文的格式要求；代码块里的 `##` 不算章节 |
| F3 | 错误 | 没有残留的「（待填写）」 |
| L1 | 错误 | 相对链接和图片指向的文件存在（不检查网址和 `#锚点`） |
| R1 | 错误 | 根目录只有 `AGENTS.md`、`README.md`、`README.zh.md`、`README.i18n.yaml`、`chats/` 和隐藏条目；`chats/` 下只有有效的月目录，月目录下只有有效会话；根目录和会话不得有 `agent_scratch/`；`chats/` 下以 `.` 开头的条目（如 `.git`、`.gitignore`）不算会话 |
| W1 | 警告 | 结论超过 300 字，或 `AGENTS.md` 超过 1500 字 |
| A1 | 警告 | `assets/` 里有超过 10MB 的文件，考虑不放进 git |
| S1 | 警告 | 会话目录没有 `.session`，无法给出续接命令 |

### 修改规则

验证命令：`python3 .agents/tests/test-layout.py`、`python3 .agents/bin/check.py`、`ruff check .agents/bin .agents/tests`。hook 的启动标记保存在根目录 `.scratch/session-hooks/`；检查器只读，补齐空目录由 SessionStart 调用 prepare 完成。

先改本文件，再改 `check.py`，两处改动放在同一个提交里。如果改的是 SUMMARY 正文格式，就把 `FORMAT_ADOPTED` 改成当天的日期；早于这个日期的正文不再检查。目录布局规则适用于所有会话，不能因日期早而跳过。
