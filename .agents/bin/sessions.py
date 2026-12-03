import argparse
import re
import subprocess
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
MONTH = re.compile(r"^\d{4}-\d{2}$")
CHAT = re.compile(r"^(\d{2})-(\d{2})-(.+)$")
LEGACY = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")
SESSION_KEY = re.compile(r"^(claude|codex|agy):[a-zA-Z0-9_-]+$")
MAX_NAME_CHARS = 10


def is_month(name: str) -> bool:
    if not MONTH.fullmatch(name):
        return False
    try:
        date.fromisoformat(f"{name}-01")
    except ValueError:
        return False
    return True


def session_identity(session: Path) -> tuple[str, str] | None:
    try:
        parts = session.resolve().relative_to(ROOT).parts
    except ValueError:
        return None
    if len(parts) != 3 or parts[0] != "chats" or not is_month(parts[1]):
        return None
    match = CHAT.fullmatch(parts[2])
    if match is None or match.group(1) != parts[1][-2:]:
        return None
    full_date = f"{parts[1]}-{match.group(2)}"
    try:
        date.fromisoformat(full_date)
    except ValueError:
        return None
    return full_date, match.group(3)


def iter_sessions() -> list[Path]:
    chats = ROOT / "chats"
    if not chats.is_dir() or chats.is_symlink():
        return []
    return sorted(
        session
        for month in chats.iterdir()
        if month.is_dir() and not month.is_symlink()
        for session in month.iterdir()
        if session.is_dir() and not session.is_symlink() and session_identity(session)
    )


def resolve_session(argument: str) -> Path:
    legacy = LEGACY.fullmatch(argument)
    if legacy:
        full_date, name = legacy.groups()
        session = ROOT / "chats" / full_date[:7] / f"{full_date[5:]}-{name}"
    else:
        session = Path(argument)
        if not session.is_absolute():
            session = ROOT / session
    if session_identity(session) is None or any(
        path.is_symlink() for path in (session, session.parent, session.parent.parent)
    ):
        raise ValueError(
            f"Invalid session path: {argument}; use chats/YYYY-MM/MM-DD-name"
        )
    return session.resolve()


def validate_key(key: str) -> None:
    if not SESSION_KEY.fullmatch(key):
        raise ValueError("Invalid session key; use claude:<id>, codex:<id>, or agy:<id>")


def ensure_chats_repo(dry_run: bool) -> None:
    """Initialize chats/ as its own local-only git repo on a fresh clone of the skeleton."""
    chats = ROOT / "chats"
    if (chats / ".git").exists() or chats.is_symlink():
        return
    if dry_run:
        print(f"would initialize local repo: {chats}")
        return
    chats.mkdir(exist_ok=True)
    subprocess.run(
        ["git", "init", "-q", "-b", "main", str(chats)], check=True
    )
    subprocess.run(
        ["git", "-C", str(chats), "config", "core.hooksPath", "../.agents/githooks"],
        check=True,
    )
    ignore = chats / ".gitignore"
    if not ignore.exists():
        ignore.write_text(".DS_Store\n.scratch/\n", encoding="utf-8")


def create_session(name: str, key: str, dry_run: bool) -> Path:
    validate_key(key)
    ensure_chats_repo(dry_run)
    if "/" in name or LEGACY.fullmatch(name):
        session = resolve_session(name)
        if not session.is_dir():
            raise ValueError(
                f"Session does not exist: {name}; pass a title to create one"
            )
    else:
        if (
            not name
            or len(name) > MAX_NAME_CHARS
            or name in {".", ".."}
            or any(ord(c) < 32 for c in name)
        ):
            raise ValueError(f"Invalid title; use 1 to {MAX_NAME_CHARS} characters")
        today = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
        session = resolve_session(f"chats/{today[:7]}/{today[5:]}-{name}")
    for folder in (
        ROOT / ".scratch",
        ROOT / "chats",
        session.parent,
        session,
        session / "assets",
        session / ".scratch",
    ):
        if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
            raise ValueError(f"Unsafe directory: {folder}")
    for filename in ("SUMMARY.md", ".session"):
        if (session / filename).is_symlink():
            raise ValueError(f"Unsafe file: {session / filename}")
    if dry_run:
        return session
    (ROOT / ".scratch").mkdir(exist_ok=True)
    (session / "assets").mkdir(parents=True, exist_ok=True)
    (session / ".scratch").mkdir(exist_ok=True)
    summary = session / "SUMMARY.md"
    if not summary.exists():
        identity = session_identity(session)
        assert identity is not None
        summary.write_text(
            f"# {identity[1]}\n\n状态：进行中\n类型：（待填写）\n\n"
            "## 结论\n（待填写）\n\n## 背景\n（待填写）\n\n"
            "## 产出\n（待填写）\n\n## 待跟进\n（待填写）\n",
            encoding="utf-8",
        )
    binding = session / ".session"
    keys = binding.read_text(encoding="utf-8").splitlines() if binding.exists() else []
    if key not in keys:
        with binding.open("a", encoding="utf-8") as stream:
            stream.write(f"{key}\n")
    return session


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create or locate chats. Example: sessions.py create 目录调整 codex:<id>"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("name")
    create.add_argument("key")
    create.add_argument("--dry-run", action="store_true")
    bound = commands.add_parser("bound")
    bound.add_argument("key")
    resolve = commands.add_parser("resolve")
    resolve.add_argument("path")
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "create":
            print(create_session(args.name, args.key, args.dry_run))
        elif args.command == "resolve":
            print(resolve_session(args.path))
        elif args.command == "prepare":
            ensure_chats_repo(args.dry_run)
            directories = [ROOT / ".scratch", ROOT / "chats"]
            for session in iter_sessions():
                directories.extend((session / "assets", session / ".scratch"))
            for directory in directories:
                if directory.is_symlink() or (
                    directory.exists() and not directory.is_dir()
                ):
                    raise ValueError(f"Unsafe directory: {directory}")
            if not args.dry_run:
                for directory in directories:
                    directory.mkdir(parents=True, exist_ok=True)
            print(f"Prepared {len(directories)} layout directories")
        else:
            validate_key(args.key)
            for session in iter_sessions():
                binding = session / ".session"
                if (
                    binding.is_file()
                    and not binding.is_symlink()
                    and args.key in binding.read_text(encoding="utf-8").splitlines()
                ):
                    print(session.relative_to(ROOT))
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
