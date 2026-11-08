"""Check session directories and workspace state against the rules in .agents/DOCS.md."""

import argparse
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
DOCS = ".agents/DOCS.md"
FORMAT_ADOPTED = (
    "2026-11-08"  # sessions dated earlier are not checked; see DOCS.md "修改规则"
)
SESSION_DIR = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")
STATUS = re.compile(r"^状态：(进行中|已完成|搁置 — .+)$")
TYPE = re.compile(r"^类型：(问答|调研|决策|排障|产出)$")
REQUIRED_SECTIONS = ["## 结论", "## 背景", "## 产出", "## 待跟进"]
TYPE_SECTIONS = {"决策": "## 备选方案", "排障": "## 根因", "调研": "## 来源"}
PLACEHOLDER = "（待填写）"
LINK = re.compile(r"!?\[[^\]]*\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)")
URL_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
MAX_NAME_CHARS = 10
CONCLUSION_BUDGET = 300
AGENTS_BUDGET = 1500
LARGE_ASSET_BYTES = 10 * 1024 * 1024
RESUME = {"claude": "claude --resume {}", "codex": "codex resume {}"}


def visible_chars(text: str) -> int:
    return len(re.sub(r"\s", "", text))


def is_session_dir(name: str) -> bool:
    return SESSION_DIR.match(name) is not None


def check_session(session: Path, errors: list[str], warnings: list[str]) -> None:
    """Append rule violations of one session directory to errors/warnings."""
    match = SESSION_DIR.match(session.name)
    if match is None or match.group(1) < FORMAT_ADOPTED:
        return
    summary = session / "SUMMARY.md"
    where = f"{session.name}/SUMMARY.md"

    def fail(rule: str, message: str) -> None:
        errors.append(f"[{rule}] {where} — {message}")

    if len(match.group(2)) > MAX_NAME_CHARS:
        errors.append(f"[D1] {session.name} — 会话名称超过 {MAX_NAME_CHARS} 个字")
    if not (session / ".session").is_file():
        warnings.append(f"[S1] {session.name} — 没有 .session，无法给出续接命令")
    for asset in (session / "assets").rglob("*"):
        if asset.is_file() and asset.stat().st_size > LARGE_ASSET_BYTES:
            warnings.append(
                f"[A1] {asset.relative_to(ROOT)} — 超过 10MB，考虑不放进 git"
            )
    if not summary.is_file():
        errors.append(f"[D1] {session.name} — 缺少 SUMMARY.md")
        return

    lines = summary.read_text(encoding="utf-8").splitlines()
    prose, in_fence = [], False
    for line in lines:
        if line.startswith("```"):
            in_fence = not in_fence
        elif not in_fence:
            prose.append(line)
    head = lines[:5] + [""] * (5 - len(lines[:5]))

    if not re.match(r"^# \S", head[0]):
        fail("F1", "第 1 行必须是 `# <标题>`")
    if head[1] or head[4]:
        fail("F1", "第 2、5 行必须是空行")
    if not STATUS.match(head[2]):
        fail("F1", "第 3 行必须是 `状态：进行中|已完成|搁置 — <原因>`")
    type_match = TYPE.match(head[3])
    if type_match is None:
        fail("F1", "第 4 行必须是 `类型：问答|调研|决策|排障|产出`")
    if (
        sum(line.startswith("状态：") for line in prose) > 1
        or sum(line.startswith("类型：") for line in prose) > 1
    ):
        fail("F1", "状态行和类型行全文只能各出现一次")

    sections = [line.rstrip() for line in prose if line.startswith("## ")]
    if "## 结论" in sections and sections[0] != "## 结论":
        fail("F2", f"第一个章节必须是 `## 结论`（现在是 {sections[0]}）")
    required = REQUIRED_SECTIONS + (
        [TYPE_SECTIONS[type_match.group(1)]]
        if type_match and type_match.group(1) in TYPE_SECTIONS
        else []
    )
    for section in required:
        if section not in sections:
            fail("F2", f"缺少 `{section}` 章节")
    if any(PLACEHOLDER in line for line in lines):
        fail("F3", f"还有未替换的「{PLACEHOLDER}」")

    for line in prose:
        for target in LINK.findall(line):
            if target.startswith("#") or URL_SCHEME.match(target):
                continue
            if not (session / unquote(target.split("#", 1)[0])).exists():
                fail("L1", f"链接目标不存在：{target}")

    if "## 结论" in sections:
        start = prose.index("## 结论") + 1
        end = next(
            (i for i in range(start, len(prose)) if prose[i].startswith("## ")),
            len(prose),
        )
        if visible_chars("".join(prose[start:end])) > CONCLUSION_BUDGET:
            warnings.append(f"[W1] {where} — 结论超过 {CONCLUSION_BUDGET} 字")


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True
    ).stdout


def stray_error(name: str) -> str:
    return f"[R1] {name} — 根目录只能放 AGENTS.md、隐藏条目和会话目录，请移进会话目录"


def check_workspace(errors: list[str], warnings: list[str]) -> list[str]:
    """Check every session and the root; return extra report lines (unfinished sessions, uncommitted changes)."""
    report: list[str] = []
    for entry in sorted(ROOT.iterdir()):
        if entry.name.startswith(".") or entry.name == "AGENTS.md":
            continue
        if not (entry.is_dir() and is_session_dir(entry.name)):
            errors.append(stray_error(entry.name))
            continue
        check_session(entry, errors, warnings)
        if entry.name[:10] < FORMAT_ADOPTED:
            continue
        summary = entry / "SUMMARY.md"
        status = (
            summary.read_text(encoding="utf-8").splitlines()[2:3]
            if summary.is_file()
            else []
        )
        if status == ["状态：进行中"] or not status:
            keys = (
                (entry / ".session").read_text(encoding="utf-8").split()
                if (entry / ".session").is_file()
                else []
            )
            commands = [
                RESUME[tool].format(sid)
                for tool, _, sid in (k.partition(":") for k in keys)
                if tool in RESUME
            ]
            report.append(
                f"- {entry.name}：进行中"
                + (f"，续接：`{commands[-1]}`" if commands else "")
            )
    if visible_chars((ROOT / "AGENTS.md").read_text(encoding="utf-8")) > AGENTS_BUDGET:
        warnings.append(
            f"[W1] AGENTS.md — 超过 {AGENTS_BUDGET} 字，把细节移到 {DOCS} 或脚本注释"
        )

    changed: dict[str, int] = {}
    for record in git("status", "--porcelain=v1", "-z", "--untracked-files=all").split(
        "\0"
    ):
        if record:
            top = record[3:].split("/", 1)[0]
            changed[top] = changed.get(top, 0) + 1
    if report:
        report.insert(0, "未完成的会话：")
    if changed:
        report.append("未提交的改动：")
        report += [
            f"- {top}（{count} 个文件）" for top, count in sorted(changed.items())
        ]
    return report


def check_staged(errors: list[str], warnings: list[str]) -> None:
    """Check root entries and session directories touched by the staged change."""
    staged = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split(
        "\0"
    )
    tops = sorted({path.split("/", 1)[0] for path in staged if path})
    for top in tops:
        if top.startswith(".") or top == "AGENTS.md":
            continue
        if is_session_dir(top):
            check_session(ROOT / top, errors, warnings)
        else:
            errors.append(stray_error(top))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=f"Check the drafts workspace against {DOCS}."
    )
    parser.add_argument(
        "sessions",
        nargs="*",
        help="session directories to check; default: whole workspace",
    )
    parser.add_argument(
        "--staged", action="store_true", help="check what the staged git change touches"
    )
    args = parser.parse_args()

    errors: list[str] = []
    warnings: list[str] = []
    report: list[str] = []
    if args.staged:
        check_staged(errors, warnings)
    elif args.sessions:
        for session in args.sessions:
            check_session(ROOT / Path(session).name, errors, warnings)
    else:
        report = check_workspace(errors, warnings)

    if errors:
        print(f"错误（规则见 {DOCS}）：")
        print("\n".join(f"- {line}" for line in errors))
    if warnings:
        print("警告：")
        print("\n".join(f"- {line}" for line in warnings))
    if report:
        print("\n".join(report))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
