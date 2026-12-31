"""Unit tests for the privileged command helpers and profile batch runner."""
import os
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.system_manager import SystemManager
from src.profile_manager import ProfileManager


class SystemManagerTest(unittest.TestCase):
    def setUp(self):
        self.manager = SystemManager()

    def test_verify_sudo_password_success_uses_single_sudo_call(self):
        completed = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
        with mock.patch("src.system_manager.subprocess.run", return_value=completed) as run:
            ok = self.manager.verify_sudo_password("secret")
        self.assertTrue(ok)
        self.assertIsNone(self.manager.password)
        args, kwargs = run.call_args
        self.assertEqual(args[0], ["sudo", "-S", "-p", "", "-v"])
        self.assertEqual(kwargs["input"], "secret\n")
        self.assertEqual(kwargs["timeout"], 15)
        self.assertEqual(kwargs["env"]["LC_ALL"], "C")
        self.assertNotIn("shell", kwargs)

    def test_verify_sudo_password_failure_does_not_store_password(self):
        completed = subprocess.CompletedProcess(args=[], returncode=1, stdout="", stderr="Sorry, try again.")
        with mock.patch("src.system_manager.subprocess.run", return_value=completed):
            ok = self.manager.verify_sudo_password("wrong")
        self.assertFalse(ok)
        self.assertIsNone(self.manager.password)

    def test_ensure_auth_only_stores_password_after_success(self):
        from src.controller import Controller

        class Dummy:
            window = None

            class _Manager:
                password = None

            manager = _Manager()

        dummy = Dummy()
        with mock.patch("src.controller.PasswordDialog") as dialog_cls:
            dialog = dialog_cls.return_value
            dialog.run.return_value = None
            dialog.success = False
            dialog.entered_password = "secret"
            self.assertFalse(Controller._ensure_auth(dummy))
            self.assertIsNone(dummy.manager.password)

        with mock.patch("src.controller.PasswordDialog") as dialog_cls:
            dialog = dialog_cls.return_value
            dialog.run.return_value = None
            dialog.success = True
            dialog.entered_password = "secret"
            self.assertTrue(Controller._ensure_auth(dummy))
            self.assertEqual(dummy.manager.password, "secret")
            dialog.cancel_pending.assert_called_once()

    def test_journal_output_needs_auth_markers(self):
        self.assertTrue(self.manager.journal_output_needs_auth(""))
        self.assertTrue(self.manager.journal_output_needs_auth("-- No entries --"))
        self.assertTrue(self.manager.journal_output_needs_auth(
            "Hint: You are not seeing messages from other users and the system."
        ))
        self.assertTrue(self.manager.journal_output_needs_auth("insufficient permissions"))
        self.assertFalse(self.manager.journal_output_needs_auth(
            "Dec 31 10:00:00 host app[1]: permission denied while reading /tmp/x"
        ))
        self.assertFalse(self.manager.journal_output_needs_auth("Started Foo."))

    def test_get_journal_log_clears_password_on_sudo_auth_failure(self):
        self.manager.password = "wrong"
        first = subprocess.CompletedProcess(args=[], returncode=0, stdout="-- No entries --", stderr="")
        sudo_fail = subprocess.CompletedProcess(args=[], returncode=1, stdout="", stderr="Sorry, try again.")
        with mock.patch("src.system_manager.subprocess.run", side_effect=[first, sudo_fail]):
            out = self.manager.get_journal_log("foo.service")
        self.assertIn("No entries", out)
        self.assertIsNone(self.manager.password)

    def test_check_sudo_password_timeout_returns_error_code(self):
        with mock.patch(
            "src.system_manager.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="sudo", timeout=15),
        ):
            self.assertEqual(self.manager.check_sudo_password("secret"), (False, "timeout"))

    def test_check_sudo_password_missing_sudo_returns_error_code(self):
        with mock.patch(
            "src.system_manager.subprocess.run",
            side_effect=FileNotFoundError("sudo"),
        ):
            self.assertEqual(self.manager.check_sudo_password("secret"), (False, "sudo_not_found"))

    def test_check_sudo_password_success_and_failure_codes(self):
        ok_result = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
        with mock.patch("src.system_manager.subprocess.run", return_value=ok_result):
            self.assertEqual(self.manager.check_sudo_password("secret"), (True, None))
        bad_result = subprocess.CompletedProcess(args=[], returncode=1, stdout="", stderr="Sorry, try again.")
        with mock.patch("src.system_manager.subprocess.run", return_value=bad_result):
            self.assertEqual(self.manager.check_sudo_password("wrong"), (False, "invalid_password"))

    def test_get_total_boot_time_empty_output(self):
        with mock.patch("src.system_manager.subprocess.check_output", return_value=""):
            self.assertEqual(self.manager.get_total_boot_time(), ("--", ""))

    def test_run_root_command_requires_password(self):
        ok, msg = self.manager.run_root_command(["systemctl", "status", "foo.service"])
        self.assertFalse(ok)
        self.assertTrue(msg)

    def test_run_root_command_rejects_shell_strings(self):
        self.manager.password = "secret"
        with self.assertRaises(TypeError):
            self.manager.run_root_command("systemctl disable foo.service")

    def test_run_root_command_passes_argv_list_without_shell(self):
        self.manager.password = "secret"
        completed = subprocess.CompletedProcess(args=[], returncode=0, stdout="done\n", stderr="")
        with mock.patch("src.system_manager.subprocess.run", return_value=completed) as run:
            ok, out = self.manager.run_root_command(
                ["systemctl", "disable", "--", "foo.service"]
            )
        self.assertTrue(ok)
        self.assertEqual(out, "done")
        args, kwargs = run.call_args
        self.assertEqual(
            args[0],
            ["sudo", "-S", "-p", "", "--", "systemctl", "disable", "--", "foo.service"],
        )
        self.assertEqual(kwargs["input"], "secret\n")
        self.assertNotIn("shell", kwargs)

    def test_run_root_command_clears_bad_password(self):
        self.manager.password = "wrong"
        completed = subprocess.CompletedProcess(args=[], returncode=1, stdout="", stderr="Sorry, try again.")
        with mock.patch("src.system_manager.subprocess.run", return_value=completed):
            ok, err = self.manager.run_root_command(["systemctl", "disable", "--", "foo.service"])
        self.assertFalse(ok)
        self.assertIn("Sorry", err)
        self.assertIsNone(self.manager.password)

    def test_run_auth_builds_systemctl_argv(self):
        self.manager.password = "secret"
        completed = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
        with mock.patch("src.system_manager.subprocess.run", return_value=completed) as run:
            ok, _ = self.manager._run_auth(["disable", "foo.service"])
        self.assertTrue(ok)
        self.assertEqual(
            run.call_args[0][0],
            ["sudo", "-S", "-p", "", "--", "systemctl", "--no-pager",
             "--no-ask-password", "disable", "--", "foo.service"],
        )


class FakeManager:
    def __init__(self):
        self.commands = []

    def clear_cache(self):
        pass

    def get_unit_file_states(self):
        return {"a.service": "enabled", "b.service": "disabled"}

    def get_services(self):
        return [
            {"name": "a.service", "active": "active"},
            {"name": "b.service", "active": "inactive"},
        ]

    def run_root_command(self, args):
        self.commands.append(list(args))
        if args[-1] == "a.service":
            return False, "boom"
        return True, ""


class ProfileBatchTest(unittest.TestCase):
    def test_batch_continues_after_a_failed_unit_and_uses_argv(self):
        fake = FakeManager()
        profiles = ProfileManager(fake)
        ok, msg = profiles.apply_profile_batch(["b.service"], ["a.service"])
        self.assertFalse(ok)
        self.assertIn("a.service", msg)
        # Profiles only touch boot configuration; a failure does not stop the rest.
        self.assertEqual(
            [(c[-3], c[-1]) for c in fake.commands],
            [("enable", "b.service"), ("disable", "a.service")],
        )
        for command in fake.commands:
            self.assertIsInstance(command, list)
            self.assertIn("--", command)


if __name__ == "__main__":
    unittest.main()
