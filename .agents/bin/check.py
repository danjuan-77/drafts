"""Check session directories and workspace state against the rules in .agents/DOCS.md."""

import argparse
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

from sessions import MAX_NAME_CHARS, ROOT, is_month, resolve_session, session_identity

DOCS = ".agents/DOCS.md"
ROOT_FILES = {"AGENTS.md", "README.md", "README.zh.md", "README.i18n.yaml"}
FORMAT_ADOPTED = (
    "2026-11-08"  # sessions dated earlier are not checked; see DOCS.md "修改规则"
)
STATUS = re.compile(r"^状态：(进行中|已完成|搁置 — .+)$")
TYPE = re.compile(r"^类型：(问答|调研|决策|排障|产出)$")
REQUIRED_SECTIONS = ["## 结论", "## 背景", "## 产出", "## 待跟进"]
TYPE_SECTIONS = {"决策": "## 备选方案", "排障": "## 根因", "调研": "## 来源"}
PLACEHOLDER = "（待填写）"
LINK = re.compile(r"!?\[[^\]]*\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)")
URL_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
CONCLUSION_BUDGET = 300
AGENTS_BUDGET = 1500
LARGE_ASSET_BYTES = 10 * 1024 * 1024
RESUME = {
    "claude": "claude --resume {}",
    "codex": "codex resume {}",
    "agy": "agy --resume {}",
}


def visible_chars(text: str) -> int:
    return len(re.sub(r"\s", "", text))


def check_session(session: Path, errors: list[str], warnings: list[str]) -> None:
    """Append rule violations of one session directory to errors/warnings."""
    identity = session_identity(session)
    if identity is None or not session.is_dir() or session.is_symlink():
        errors.append(
            f"[D1] {session} — 会话路径或日期无效，请用 chats/YYYY-MM/MM-DD-名称"
        )
        return
    full_date, name = identity
    summary = session / "SUMMARY.md"
    relative = session.relative_to(ROOT)
    where = f"{relative}/SUMMARY.md"

    def fail(rule: str, message: str) -> None:
        errors.append(f"[{rule}] {where} — {message}")

    if len(name) > MAX_NAME_CHARS:
        errors.append(f"[D1] {relative} — 会话名称超过 {MAX_NAME_CHARS} 个字")
    for folder in ("assets", ".scratch"):
        if not (session / folder).is_dir() or (session / folder).is_symlink():
            errors.append(f"[D1] {relative} — 缺少 {folder}/ 目录或目录是符号链接")
    if (session / "agent_scratch").exists():
        errors.append(f"[R1] {relative} — 临时目录必须使用 .scratch/")
    if not (session / ".session").is_file():
        warnings.append(f"[S1] {relative} — 没有 .session，无法给出续接命令")
    for asset in (session / "assets").rglob("*"):
        if asset.is_file() and asset.stat().st_size > LARGE_ASSET_BYTES:
            warnings.append(
                f"[A1] {asset.relative_to(ROOT)} — 超过 10MB，考虑不放进 git"
            )
    if not summary.is_file():
        errors.append(f"[D1] {relative} — 缺少 SUMMARY.md")
        return
    if full_date < FORMAT_ADOPTED:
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


def changed_root_entries(since: Path) -> list[str]:
    """Root entries created or modified after `since`, excluding hidden ones and allowed names."""
    cutoff = since.stat().st_mtime
    changed = []
    for entry in sorted(ROOT.iterdir()):
        if entry.name.startswith(".") or entry.name in ROOT_FILES or entry.name == "chats":
            continue
        if entry.lstat().st_mtime > cutoff:
            changed.append(entry.name)
    return sorted(changed)


def git(*args: str, repo: Path = ROOT) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout


def stray_error(name: str) -> str:
    return f"[R1] {name} — 根目录只能放 AGENTS.md、README 和 chats/，请移进会话目录"


def check_workspace(errors: list[str], warnings: list[str]) -> list[str]:
    """Check every session and the root; return extra report lines (unfinished sessions, uncommitted changes)."""
    report: list[str] = []
    for entry in sorted(ROOT.iterdir()):
        if entry.name.startswith(".") or entry.name in ROOT_FILES:
            continue
        if entry.name != "chats" or not entry.is_dir() or entry.is_symlink():
            errors.append(stray_error(entry.name))
    scratch = ROOT / ".scratch"
    if not scratch.is_dir() or scratch.is_symlink():
        errors.append("[R1] .scratch/ — 根目录必须有临时目录，且不能是符号链接")
    chats = ROOT / "chats"
    if not chats.is_dir() or chats.is_symlink():
        errors.append("[R1] chats/ — 缺少会话容器目录或目录是符号链接")
        months = []
    else:
        months = sorted(chats.iterdir())
    sessions: list[Path] = []
    for month in months:
        if month.name.startswith("."):
            continue
        if not is_month(month.name) or not month.is_dir() or month.is_symlink():
            errors.append(f"[R1] {month.relative_to(ROOT)} — 必须是 YYYY-MM 月目录")
            continue
        sessions.extend(
            entry
            for entry in sorted(month.iterdir())
            if not entry.name.startswith(".")
        )
    for entry in sessions:
        check_session(entry, errors, warnings)
        identity = session_identity(entry)
        if identity is None or identity[0] < FORMAT_ADOPTED or entry.is_symlink():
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
                f"- {entry.relative_to(ROOT)}：进行中"
                + (f"，续接：`{commands[-1]}`" if commands else "")
            )
    if visible_chars((ROOT / "AGENTS.md").read_text(encoding="utf-8")) > AGENTS_BUDGET:
        warnings.append(
            f"[W1] AGENTS.md — 超过 {AGENTS_BUDGET} 字，把细节移到 {DOCS} 或脚本注释"
        )

    changed: dict[str, int] = {}
    records: list[str] = []
    if (chats / ".git").exists():
        records = git(
            "status", "--porcelain=v1", "-z", "--untracked-files=all", repo=chats
        ).split("\0")
    pending = iter(records)
    for record in pending:
        if not record:
            continue
        parts = record[3:].split("/")
        top = "/".join(parts[:2]) if len(parts) > 2 else parts[0]
        changed[top] = changed.get(top, 0) + 1
        if "R" in record[:2] or "C" in record[:2]:
            next(pending, None)
    if report:
        report.insert(0, "未完成的会话：")
    if changed:
        report.append("未提交的改动：")
        report += [
            f"- {top}（{count} 个文件）" for top, count in sorted(changed.items())
        ]
    return report


def check_staged(errors: list[str], warnings: list[str]) -> None:
    """Check root entries (outer repo) or session directories (chats repo) touched by the staged change."""
    top_level = Path(
        subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    ).resolve()
    staged = git(
        "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z", repo=top_level
    ).split("\0")
    checked: set[Path] = set()
    if top_level == (ROOT / "chats").resolve():
        for path in staged:
            parts = Path(path).parts
            if len(parts) >= 3 and is_month(parts[0]):
                session = ROOT / "chats" / parts[0] / parts[1]
                if session not in checked:
                    check_session(session, errors, warnings)
                    checked.add(session)
        return
    for path in staged:
        if not path:
            continue
        parts = Path(path).parts
        top = parts[0]
        if top.startswith(".") or top in ROOT_FILES:
            continue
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
    parser.add_argument(
        "--changed-since",
        type=Path,
        metavar="MARKER",
        help="print root entries created or modified after MARKER, one per line",
    )
    args = parser.parse_args()

    if args.changed_since is not None:
        found = changed_root_entries(args.changed_since)
        if found:
            print("\n".join(found))
            sys.exit(1)
        sys.exit(0)

    errors: list[str] = []
    warnings: list[str] = []
    report: list[str] = []
    if args.staged:
        check_staged(errors, warnings)
    elif args.sessions:
        for session in args.sessions:
            try:
                check_session(resolve_session(session), errors, warnings)
            except ValueError as error:
                errors.append(f"[D1] {error}")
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
