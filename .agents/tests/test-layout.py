import json
import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
VALID_SUMMARY = "# 对话\n\n状态：已完成\n类型：问答\n\n## 结论\n完成。\n\n## 背景\n无\n\n## 产出\n无\n\n## 待跟进\n无\n"


class LayoutTests(unittest.TestCase):
    def setUp(self) -> None:
        (ROOT / ".scratch").mkdir(exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(
            prefix="layout-test-", dir=ROOT / ".scratch"
        )
        self.repo = Path(self.temporary.name)
        shutil.copytree(
            ROOT / ".agents",
            self.repo / ".agents",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        shutil.copy(ROOT / "AGENTS.md", self.repo)
        shutil.copy(ROOT / ".gitignore", self.repo)
        for name in ("README.md", "README.zh.md", "README.i18n.yaml"):
            shutil.copy(ROOT / name, self.repo)
        (self.repo / ".scratch").mkdir()
        (self.repo / "chats").mkdir()
        self.run_command("git", "init", "-q", "-b", "main")
        self.run_command("git", "config", "user.name", "Layout Test")
        self.run_command("git", "config", "user.email", "layout-test@example.invalid")
        self.run_command("git", "config", "core.hooksPath", ".agents/githooks")
        self.chats = self.repo / "chats"
        self.run_command("git", "init", "-q", "-b", "main", "chats")
        (self.chats / ".gitignore").write_text(".DS_Store\n.scratch/\n")
        self.run_chat_command("git", "config", "user.name", "Layout Test")
        self.run_chat_command(
            "git", "config", "user.email", "layout-test@example.invalid"
        )
        self.run_chat_command(
            "git", "config", "core.hooksPath", "../.agents/githooks"
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def run_command(
        self, *arguments: str, input_text: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            arguments, cwd=self.repo, input=input_text, text=True, capture_output=True
        )

    def run_chat_command(
        self, *arguments: str, input_text: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            arguments, cwd=self.chats, input=input_text, text=True, capture_output=True
        )

    def make_chat(
        self, path: str = "chats/2026-11/11-17-测试", key: str = "codex:test"
    ) -> Path:
        chat = self.repo / path
        (chat / "assets").mkdir(parents=True)
        (chat / ".scratch").mkdir()
        (chat / "SUMMARY.md").write_text(VALID_SUMMARY)
        (chat / ".session").write_text(key + "\n")
        return chat

    def check(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return self.run_command("python3", ".agents/bin/check.py", *arguments)

    def check_in_chats(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["python3", "../.agents/bin/check.py", *arguments],
            cwd=self.chats,
            text=True,
            capture_output=True,
        )

    def hook(
        self, event: str, sid: str = "test", active: bool = False
    ) -> subprocess.CompletedProcess[str]:
        return self.run_command(
            "sh",
            ".agents/hooks/session-hook.sh",
            event,
            "codex",
            input_text=json.dumps({"session_id": sid, "stop_hook_active": active}),
        )

    def test_create_dry_run_and_duplicate_binding(self) -> None:
        preview = self.run_command(
            "sh", ".agents/bin/new-session.sh", "测试", "codex:test", "--dry-run"
        )
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertFalse(Path(preview.stdout.strip()).exists())
        created = self.run_command(
            "sh", ".agents/bin/new-session.sh", "测试", "codex:test"
        )
        self.assertEqual(created.returncode, 0, created.stderr)
        chat = Path(created.stdout.strip())
        self.assertEqual(chat.parent.parent, self.repo / "chats")
        self.assertTrue((chat / ".scratch").is_dir())
        self.assertFalse((chat / "agent_scratch").exists())
        self.run_command("sh", ".agents/bin/new-session.sh", str(chat), "codex:test")
        self.assertEqual((chat / ".session").read_text(), "codex:test\n")

    def test_legacy_and_full_paths_resume_same_chat(self) -> None:
        chat = self.make_chat()
        for argument in ("2026-11-17-测试", "chats/2026-11/11-17-测试", str(chat)):
            resumed = self.run_command(
                "sh", ".agents/bin/new-session.sh", argument, "claude:resume"
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            self.assertEqual(Path(resumed.stdout.strip()), chat)
            checked = self.check(argument)
            self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertEqual((chat / ".session").read_text(), "codex:test\nclaude:resume\n")

    def test_invalid_dates_and_outside_paths_fail(self) -> None:
        for argument in (
            "chats/2026-11/12-17-错误",
            "chats/2026-02/02-30-错误",
            "../outside",
            ".",
        ):
            checked = self.check(argument)
            self.assertNotEqual(checked.returncode, 0, argument)
            self.assertIn("[D1]", checked.stdout)
        invalid = self.run_command(
            "sh", ".agents/bin/new-session.sh", "测试", "codex:../outside"
        )
        self.assertNotEqual(invalid.returncode, 0)

    def test_invalid_month_container_fails(self) -> None:
        (self.repo / "chats/not-a-month").mkdir()
        self.assertNotEqual(self.check().returncode, 0)

    def test_empty_invalid_calendar_month_fails(self) -> None:
        (self.repo / "chats/2026-13").mkdir()
        self.assertNotEqual(self.check().returncode, 0)

    def test_symlink_month_is_not_used_for_creation(self) -> None:
        month = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m")
        (self.repo / "chats/2000-01").mkdir()
        (self.repo / "chats" / month).symlink_to(
            self.repo / "chats/2000-01", target_is_directory=True
        )
        created = self.run_command(
            "sh", ".agents/bin/new-session.sh", "测试", "codex:test"
        )
        self.assertNotEqual(created.returncode, 0)
        self.assertEqual(list((self.repo / "chats/2000-01").iterdir()), [])

    def test_missing_summary_and_scratch_are_reported(self) -> None:
        chat = self.make_chat()
        (chat / "SUMMARY.md").unlink()
        (chat / ".scratch").rmdir()
        checked = self.check()
        self.assertNotEqual(checked.returncode, 0)
        self.assertIn("缺少 SUMMARY.md", checked.stdout)
        self.assertIn(".scratch/", checked.stdout)

    def test_old_layout_is_rejected(self) -> None:
        (self.repo / "2026-11-17-旧目录").mkdir()
        checked = self.check()
        self.assertNotEqual(checked.returncode, 0)
        self.assertIn("[R1]", checked.stdout)

    def test_root_allows_readme_and_rejects_other_files(self) -> None:
        self.make_chat()
        allowed = self.check()
        self.assertEqual(allowed.returncode, 0, allowed.stdout)
        (self.repo / "NOTES.md").write_text("stray")
        rejected = self.check()
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("NOTES.md", rejected.stdout)
        self.run_command("git", "add", "README.md")
        self.assertEqual(self.check("--staged").returncode, 0)
        self.run_command("git", "add", "NOTES.md")
        self.assertNotEqual(self.check("--staged").returncode, 0)

    def test_changed_since_ignores_readme_and_reports_stray(self) -> None:
        self.make_chat()
        marker = self.repo / ".scratch/marker"
        marker.write_text("")
        os.utime(marker, (1, 1))
        (self.repo / "README.md").touch()
        (self.repo / "AGENTS.md").touch()
        quiet = self.check("--changed-since", str(marker))
        self.assertEqual(quiet.returncode, 0, quiet.stdout)
        (self.repo / "stray.txt").write_text("stray")
        noisy = self.check("--changed-since", str(marker))
        self.assertEqual(noisy.returncode, 1)
        self.assertEqual(noisy.stdout.strip(), "stray.txt")

    def test_legacy_scratch_is_rejected_inside_chat(self) -> None:
        chat = self.make_chat()
        (chat / "agent_scratch").mkdir()
        self.assertNotEqual(self.check().returncode, 0)

    def test_staged_nested_chat_and_scratch_ignore(self) -> None:
        chat = self.make_chat()
        (chat / ".scratch/private.txt").write_text("temporary")
        (self.repo / ".scratch/private.txt").write_text("temporary")
        self.run_command("git", "add", ".")
        self.assertEqual(self.check("--staged").returncode, 0)
        tracked = self.run_command("git", "ls-files").stdout
        self.assertNotIn("private.txt", tracked)
        self.assertNotIn("chats/", tracked)
        self.run_chat_command("git", "add", "-A")
        self.assertEqual(self.check_in_chats("--staged").returncode, 0)
        self.assertNotIn("private.txt", self.run_chat_command("git", "ls-files").stdout)
        (chat / "SUMMARY.md").write_text(VALID_SUMMARY.replace("## 产出", "## 附件"))
        self.run_chat_command("git", "add", "-A")
        self.assertNotEqual(self.check_in_chats("--staged").returncode, 0)

    def test_relative_links_use_chat_directory(self) -> None:
        chat = self.make_chat()
        (chat / "SUMMARY.md").write_text(
            VALID_SUMMARY.replace("完成。", "[规则](../../../AGENTS.md)。")
        )
        self.assertEqual(self.check().returncode, 0)

    def test_start_and_stop_preserve_unrelated_staging(self) -> None:
        chat = self.make_chat("chats/2026-11/11-17-带 空格")
        self.run_command("git", "add", ".")
        self.run_command("git", "commit", "-q", "-m", "test: initial")
        self.run_chat_command("git", "add", "-A")
        self.run_chat_command("git", "commit", "-q", "-m", "test: initial")
        (self.repo / ".unrelated").write_text("keep staged")
        self.run_command("git", "add", ".unrelated")
        started = self.hook("start")
        self.assertIn("chats/2026-11/11-17-带 空格", started.stdout)
        self.assertIn("继续在那里工作。\nSUMMARY 格式", started.stdout)
        (chat / "SUMMARY.md").write_text(VALID_SUMMARY.replace("完成。", "已修改。"))
        stopped = self.hook("stop")
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertNotIn('"decision": "block"', stopped.stdout)
        self.assertEqual(
            self.run_command("git", "diff", "--cached", "--name-only").stdout.strip(),
            ".unrelated",
        )
        self.assertEqual(
            self.run_chat_command(
                "git", "show", "-s", "--format=%s", "HEAD"
            ).stdout.strip(),
            "docs(session): 带 空格",
        )
        self.assertEqual(
            self.run_chat_command("git", "status", "--porcelain").stdout.strip(), ""
        )

    def test_stop_blocks_stray_root_file_once(self) -> None:
        self.make_chat()
        self.hook("start")
        marker = self.repo / ".scratch/session-hooks/codex-test"
        os.utime(marker, (1, 1))
        (self.repo / "unexpected.txt").write_text("stray")
        stopped = self.hook("stop")
        self.assertEqual(json.loads(stopped.stdout)["decision"], "block")
        self.assertEqual(self.hook("stop", active=True).stdout, "")

    def test_start_discovers_multiple_bound_chats(self) -> None:
        self.make_chat("chats/2026-10/10-31-前月")
        self.make_chat("chats/2026-11/11-17-当月")
        started = self.hook("start")
        self.assertIn("chats/2026-10/10-31-前月", started.stdout)
        self.assertIn("chats/2026-11/11-17-当月", started.stdout)

    def test_start_restores_empty_ignored_directories_after_clone(self) -> None:
        chat = self.make_chat()
        (chat / "assets").rmdir()
        (chat / ".scratch").rmdir()
        summary = (chat / "SUMMARY.md").read_bytes()
        binding = (chat / ".session").read_bytes()
        started = self.hook("start")
        self.assertEqual(started.returncode, 0, started.stderr)
        self.assertTrue((chat / "assets").is_dir())
        self.assertTrue((chat / ".scratch").is_dir())
        self.assertEqual((chat / "SUMMARY.md").read_bytes(), summary)
        self.assertEqual((chat / ".session").read_bytes(), binding)
        self.assertEqual(self.check().returncode, 0)

    def test_fresh_clone_initializes_local_chats_repo(self) -> None:
        shutil.rmtree(self.chats)
        created = self.run_command(
            "sh", ".agents/bin/new-session.sh", "新会话", "codex:fresh"
        )
        self.assertEqual(created.returncode, 0, created.stderr)
        self.assertTrue((self.chats / ".git").is_dir())
        self.assertEqual(
            self.run_chat_command("git", "branch", "--show-current").stdout.strip(),
            "main",
        )
        self.assertEqual(
            self.run_chat_command("git", "config", "core.hooksPath").stdout.strip(),
            "../.agents/githooks",
        )
        self.assertTrue((self.chats / ".gitignore").is_file())
        summary = Path(created.stdout.strip())
        self.assertTrue((summary / "SUMMARY.md").is_file())
        self.assertTrue((summary / ".session").is_file())

    def test_agy_hooks_start_stop_and_commit(self) -> None:
        config = json.loads((self.repo / ".agents/hooks.json").read_text())
        self.assertIn("session-hooks", config)
        chat = self.make_chat("chats/2026-11/11-17-agy测试", key="agy:conv-1")
        self.run_command("git", "add", ".")
        self.run_command("git", "commit", "-q", "-m", "test: initial")
        self.run_chat_command("git", "add", "-A")
        self.run_chat_command("git", "commit", "-q", "-m", "test: initial")

        started = self.run_command(
            "sh",
            ".agents/hooks/session-hook.sh",
            "start",
            "agy",
            input_text=json.dumps({"conversationId": "conv-1"}),
        )
        self.assertEqual(started.returncode, 0, started.stderr)
        start_payload = json.loads(started.stdout)
        injected = start_payload["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("本会话标识：agy:conv-1", injected)
        self.assertIn("chats/2026-11/11-17-agy测试", injected)

        # Unbound conversation should ask to continue once, then allow when continuationActive=true.
        unbound = self.run_command(
            "sh",
            ".agents/hooks/session-hook.sh",
            "stop",
            "agy",
            input_text=json.dumps({"conversationId": "conv-unbound", "continuationActive": False}),
        )
        self.assertEqual(unbound.returncode, 0, unbound.stderr)
        self.assertEqual(json.loads(unbound.stdout)["decision"], "continue")

        repeated = self.run_command(
            "sh",
            ".agents/hooks/session-hook.sh",
            "stop",
            "agy",
            input_text=json.dumps({"conversationId": "conv-unbound", "continuationActive": True}),
        )
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertEqual(json.loads(repeated.stdout), {})

        canceled = self.run_command(
            "sh",
            ".agents/hooks/session-hook.sh",
            "stop",
            "agy",
            input_text=json.dumps(
                {"conversationId": "conv-unbound", "terminationReason": "USER_CANCELED"}
            ),
        )
        self.assertEqual(canceled.returncode, 0, canceled.stderr)
        self.assertEqual(json.loads(canceled.stdout), {})

        # Bound conversation with valid edit should auto-commit and return {}.
        (chat / "SUMMARY.md").write_text(VALID_SUMMARY.replace("完成。", "agy 已修改。"))
        stopped = self.run_command(
            "sh",
            ".agents/hooks/session-hook.sh",
            "stop",
            "agy",
            input_text=json.dumps(
                {
                    "conversationId": "conv-1",
                    "continuationActive": False,
                    "terminationReason": "NO_TOOL_CALL",
                }
            ),
        )
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertEqual(json.loads(stopped.stdout), {})
        self.assertEqual(
            self.run_chat_command("git", "show", "-s", "--format=%s", "HEAD").stdout.strip(),
            "docs(session): agy测试",
        )
        self.assertEqual(
            self.run_chat_command("git", "status", "--porcelain").stdout.strip(), ""
        )


if __name__ == "__main__":
    unittest.main()
