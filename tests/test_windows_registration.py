import ctypes
from decimal import Decimal
import sys
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from ai_lab import personal_api as api
from ai_lab.windows_credentials import (
    CredentialMissing, GENERIC, NOT_FOUND, TARGETS, WindowsCredentials, registration_window,
)


DUMMY_KEY = "sk-ant-api-dummy-offline-registration"


@unittest.skipUnless(sys.platform == "win32", "Windows Credential Manager is required")
class RegistrationWindowTests(unittest.TestCase):
    def open_window(self, *args):
        import tkinter as tk

        try:
            self.window = registration_window("anthropic", *args)
        except tk.TclError:
            self.skipTest("No interactive Tk desktop")
        self.addCleanup(self.close_if_open)
        self.destroyed = False
        self.window.bind("<Destroy>", self.on_destroy)
        self.window.update()
        self.entry = self.window.nametowidget("form.key")
        self.status = self.window.nametowidget("form.status")
        self.save = self.window.nametowidget("form.save")
        self.close = self.window.nametowidget("form.close")

    def on_destroy(self, event):
        if event.widget is self.window:
            self.destroyed = True

    def close_if_open(self):
        if not self.destroyed:
            self.window.destroy()

    def test_wrong_provider_is_visible_and_does_not_save_or_close(self):
        factory = Mock()
        self.open_window(factory)
        self.entry.insert(0, "sk-proj-dummy-offline")
        self.save.invoke()
        self.window.update()
        self.assertIn("形式を確認", self.status.cget("text"))
        self.assertTrue(self.window.winfo_viewable())
        self.assertEqual(self.entry.cget("show"), "*")
        self.assertFalse(self.save.instate(["disabled"]))
        factory.assert_not_called()

    def test_save_and_readback_errors_stay_visible_without_reentry(self):
        store = Mock()
        self.open_window(lambda: store)
        self.entry.insert(0, DUMMY_KEY)
        store.put.side_effect = OSError("synthetic write failure")
        self.save.invoke()
        self.assertIn("書き込みに失敗", self.status.cget("text"))
        self.assertTrue(self.window.winfo_viewable())
        store.get.assert_not_called()

        store.put.side_effect = None
        store.get.return_value = "different-dummy-value"
        self.save.invoke()
        self.assertIn("読み戻せませんでした", self.status.cget("text"))
        self.assertTrue(self.window.winfo_viewable())
        self.assertEqual(self.entry.get(), DUMMY_KEY)

        store.get.return_value = DUMMY_KEY
        self.save.invoke()
        self.assertIn("登録を確認しました", self.status.cget("text"))
        self.assertEqual(self.entry.get(), "")
        self.assertTrue(self.window.winfo_viewable())

    def check_real_dummy_registration(self, dummy_key):
        target = f"ai-experiment-lab-test/registration-{uuid4()}"
        with patch.dict(TARGETS, {"anthropic": target}):
            store = WindowsCredentials()
            with self.assertRaises(CredentialMissing):
                store.get("anthropic")
            try:
                self.open_window()
                self.entry.insert(0, dummy_key)
                self.save.invoke()
                self.window.update()
                self.assertIn("登録を確認しました", self.status.cget("text"))
                self.assertTrue(self.window.winfo_viewable())
                self.assertEqual(WindowsCredentials().get("anthropic"), dummy_key)
                self.assertTrue(self.save.instate(["disabled"]))
                self.assertEqual(self.close.cget("text"), "確認して閉じる")

                with patch.object(api, "_http", side_effect=[
                    {"input_tokens": 10},
                    {"usage": {"input_tokens": 10, "output_tokens": 12}},
                ]) as http:
                    client = api.PersonalApi("anthropic", api.Limits(1, Decimal("1"), 30))
                    client.complete("claude-haiku-5-5", [{"role": "user", "content": "Fictional."}], 32)
                self.assertEqual(http.call_count, 2)
                for call in http.call_args_list:
                    self.assertEqual(call.args[:2], ("anthropic", dummy_key))

                self.window.tk.call(self.window.protocol("WM_DELETE_WINDOW"))
                self.close.focus_force()
                self.window.update()
                self.assertEqual(self.window.focus_get(), self.close)
                self.close.event_generate("<KeyPress-Return>", when="tail")
                self.window.update()
                self.assertTrue(self.window.winfo_viewable())
                self.close.invoke()
                self.assertTrue(self.destroyed)
            finally:
                if not store.delete(target, GENERIC, 0):
                    self.assertEqual(ctypes.get_last_error(), NOT_FOUND)
            with self.assertRaises(CredentialMissing):
                store.get("anthropic")

    def test_save_legacy_console_key_and_wait_for_acknowledgment(self):
        self.check_real_dummy_registration(DUMMY_KEY)

    def test_save_personal_console_key_and_wait_for_acknowledgment(self):
        self.check_real_dummy_registration("sk-ant-usr-dummy-offline-registration")
