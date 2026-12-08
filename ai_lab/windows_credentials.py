"""Read and register personal API credentials under the current Windows user."""

import argparse
import ctypes
from ctypes import wintypes
import re
import sys
from uuid import uuid4


TARGETS = {
    "anthropic": "ai-experiment-lab/anthropic",
    "openai": "ai-experiment-lab/openai",
}
GENERIC = 1
LOCAL_MACHINE = 2
NOT_FOUND = 1168
MAX_BLOB_BYTES = 2560
KEY_FORMAT = re.compile(r"[!-~]{1,1280}")


class CredentialError(RuntimeError):
    pass


class CredentialMissing(CredentialError):
    pass


class Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.c_void_p),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


def _validate(value):
    if not KEY_FORMAT.fullmatch(value):
        raise CredentialError("invalid_credential_format")
    return value


def _validate_provider(provider, value):
    _validate(value)
    # Accept only the first-party Developer key types supported by this runner.
    matches = (
        value.startswith(("sk-ant-api", "sk-ant-usr-"))
        if provider == "anthropic"
        else value.startswith(("sk-proj-", "sk-svcacct-"))
    )
    if not matches:
        raise CredentialError("credential_does_not_match_provider")
    return value


class WindowsCredentials:
    def __init__(self):
        if sys.platform != "win32":
            raise CredentialError("windows_credential_manager_unavailable")
        api = ctypes.WinDLL("Advapi32", use_last_error=True)
        pointer = ctypes.POINTER(Credential)
        self.read = api.CredReadW
        self.read.argtypes = (
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(pointer)
        )
        self.read.restype = wintypes.BOOL
        self.write = api.CredWriteW
        self.write.argtypes = (pointer, wintypes.DWORD)
        self.write.restype = wintypes.BOOL
        self.free = api.CredFree
        self.free.argtypes = (ctypes.c_void_p,)
        self.free.restype = None
        self.delete = api.CredDeleteW
        self.delete.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD)
        self.delete.restype = wintypes.BOOL

    def _get(self, target):
        ptr = ctypes.POINTER(Credential)()
        if not self.read(target, GENERIC, 0, ctypes.byref(ptr)):
            code = ctypes.get_last_error()
            if code == NOT_FOUND:
                raise CredentialMissing("credential_not_registered")
            raise CredentialError(f"credential_read_failed_{code}")
        try:
            credential = ptr.contents
            size = credential.CredentialBlobSize
            if not credential.CredentialBlob or not 0 < size <= MAX_BLOB_BYTES or size % 2:
                raise CredentialError("invalid_credential_blob")
            value = ctypes.wstring_at(credential.CredentialBlob, size // 2).removesuffix("\0")
            return _validate(value)
        finally:
            self.free(ptr)

    def _put(self, target, value):
        buffer = ctypes.create_unicode_buffer(_validate(value))
        byte_count = ctypes.sizeof(buffer)
        credential = Credential(
            Type=GENERIC, TargetName=target, UserName="api-key", Persist=LOCAL_MACHINE,
            CredentialBlobSize=byte_count - ctypes.sizeof(ctypes.c_wchar),
            CredentialBlob=ctypes.addressof(buffer),
        )
        try:
            if not self.write(ctypes.byref(credential), 0):
                raise CredentialError(f"credential_write_failed_{ctypes.get_last_error()}")
        finally:
            ctypes.memset(buffer, 0, byte_count)

    def get(self, provider):
        return _validate_provider(provider, self._get(TARGETS[provider]))

    def put(self, provider, value):
        self._put(TARGETS[provider], _validate_provider(provider, value))


def check_windows_vault():
    store = WindowsCredentials()
    target = f"ai-experiment-lab-test/{uuid4()}"
    synthetic_key = "dummy-offline-credential"
    try:
        try:
            store._get(target)
        except CredentialMissing:
            pass
        else:
            raise CredentialError("dummy_target_already_exists")
        store._put(target, synthetic_key)
        if WindowsCredentials()._get(target) != synthetic_key:
            raise CredentialError("dummy_round_trip_failed")
    finally:
        if not store.delete(target, GENERIC, 0) and ctypes.get_last_error() != NOT_FOUND:
            raise CredentialError("dummy_cleanup_failed")
    try:
        store._get(target)
    except CredentialMissing:
        return
    raise CredentialError("dummy_cleanup_not_verified")


def registration_window(provider, store_factory=WindowsCredentials):
    import tkinter as tk
    from tkinter import ttk

    window = tk.Tk()
    label = {"anthropic": "Anthropic", "openai": "OpenAI"}[provider]
    window.title(f"AI実験室 | {label} APIキー登録")
    window.resizable(False, False)
    frame = ttk.Frame(window, name="form", padding=20)
    frame.grid()
    ttk.Label(frame, text=f"個人用 {label} APIキーを入力してください。").grid(
        row=0, column=0, columnspan=2, sticky="w"
    )
    ttk.Label(frame, text=f"Windows資格情報の保存先  {TARGETS[provider]}").grid(
        row=1, column=0, columnspan=2, sticky="w"
    )
    entry = ttk.Entry(frame, name="key", width=62, show="*")
    entry.grid(row=2, column=0, columnspan=2, pady=10, sticky="ew")
    status = ttk.Label(
        frame, name="status", wraplength=440,
        text="「登録・更新」を押すと保存し、読み戻して確認します。",
    )
    status.grid(row=3, column=0, columnspan=2, sticky="w")

    def show_error(message):
        status.configure(text=message, foreground="#a12622")
        entry.focus_set()

    def save():
        value = entry.get()
        try:
            _validate_provider(provider, value)
        except CredentialError:
            show_error(f"登録できませんでした。個人用 {label} APIキーの形式を確認してください。")
            entry.selection_range(0, tk.END)
            return
        try:
            store_factory().put(provider, value)
        except Exception:
            show_error("登録できませんでした。Windows資格情報への書き込みに失敗しました。")
            return
        try:
            verified = store_factory().get(provider) == value
        except Exception:
            verified = False
        if not verified:
            show_error("登録を確認できませんでした。同じ保存先から読み戻せませんでした。再度「登録・更新」を押せます。")
            return

        entry.delete(0, tk.END)
        entry.configure(state="disabled")
        status.configure(
            text="登録を確認しました。保存先から同じ値を読み戻せました。"
                 "「確認して閉じる」を押し、チャットに「登録しました」とだけ送信してください。",
            foreground="#14653b",
        )
        save_button.configure(state="disabled")
        close_button.configure(text="確認して閉じる")
        # Once saved, keep the confirmation visible until the user clicks its button.
        window.protocol("WM_DELETE_WINDOW", close_button.focus_set)

    def on_enter(_event):
        save_button.invoke()
        return "break"

    save_button = ttk.Button(frame, name="save", text="登録・更新", command=save)
    save_button.grid(row=4, column=0, pady=(12, 0), sticky="w")
    close_button = ttk.Button(frame, name="close", text="キャンセル", command=window.destroy)
    close_button.grid(row=4, column=1, sticky="e")
    window.bind("<Return>", on_enter)
    window.protocol("WM_DELETE_WINDOW", window.destroy)
    entry.focus_set()
    return window


def register(provider):
    registration_window(provider).mainloop()

def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--register", choices=TARGETS)
    group.add_argument("--check-windows-vault", action="store_true")
    args = parser.parse_args()
    try:
        if args.check_windows_vault:
            check_windows_vault()
            print("Windows Credential Manager: offline dummy round trip and cleanup passed")
        else:
            register(args.register)
    except CredentialError as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
