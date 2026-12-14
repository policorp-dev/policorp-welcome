from __future__ import annotations

import os
from pathlib import Path
import pwd
import subprocess

from i18n import _

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk


_UI_FILE = str(Path(__file__).with_name("admin_password.ui"))
_PASSWORD_HELPER = Path("/usr/share/policorp-linux-welcome/scripts/update-config")
_LEGACY_MAX_PASSWORD_BYTES = 128

@Gtk.Template(filename=_UI_FILE)
class AdminPasswordPage(Gtk.Box):
    __gtype_name__ = "AdminPasswordPage"

    security_image: Gtk.Picture = Gtk.Template.Child()
    left_info_label: Gtk.Label = Gtk.Template.Child()
    entry_password: Gtk.Widget = Gtk.Template.Child()
    entry_confirm: Gtk.Widget = Gtk.Template.Child()
    chk_terms: Adw.SwitchRow = Gtk.Template.Child()
    btn_save: Gtk.Button = Gtk.Template.Child()
    status_label: Gtk.Label = Gtk.Template.Child()

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.init_template()
        self._password_process: subprocess.Popen | None = None
        self.btn_save.set_sensitive(False)
        self.entry_password.connect("notify::text", self._on_password_changed)
        self.entry_confirm.connect("notify::text", self._on_password_changed)
        self.btn_save.connect("clicked", self._on_save_clicked)
        try:
            proj_images = Path(__file__).resolve().parents[2] / "images"
            security_medium_png = proj_images / "security-medium.png"

            self.security_image.set_filename(str(security_medium_png))
            self.security_image.set_file(Gio.File.new_for_path(str(security_medium_png)))
        except Exception as ex:
            print(f"Error loading image : {ex}")

    def _on_password_changed(self, *_args) -> None:
        password = self.entry_password.get_text()
        self.btn_save.set_sensitive(
            self._passwords_match() and self._password_process is None
        )
        confirmation = self.entry_confirm.get_text()
        if (
            self._password_process is None
            and password
            and confirmation
            and password != confirmation
        ):
            self._show_status(_("As senhas não correspondem."), error=True)
        else:
            self.status_label.set_visible(False)

    def _on_save_clicked(self, *_args) -> None:
        password = self.entry_password.get_text()
        if not self._passwords_match():
            confirmation = self.entry_confirm.get_text()
            if password and confirmation and password != confirmation:
                self._show_status(_("As senhas não correspondem."), error=True)
            else:
                self.status_label.set_visible(False)
            return

        if not self._password_helper_is_compatible():
            return

        user_name = self._current_user_name()
        if user_name is None:
            return

        change_user = self.chk_terms.get_active()
        command = [
            "pkexec",
            str(_PASSWORD_HELPER),
            user_name,
            "True" if change_user else "False",
        ]

        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
                start_new_session=True,
            )
        except OSError:
            return

        payload = bytearray(password.encode("utf-8"))
        payload.append(ord("\n"))
        try:
            if process.stdin is None:
                raise OSError("A entrada do auxiliar não foi aberta.")
            offset = 0
            while offset < len(payload):
                written = os.write(
                    process.stdin.fileno(), memoryview(payload)[offset:]
                )
                if written <= 0:
                    raise OSError("A entrada do auxiliar foi encerrada.")
                offset += written
            process.stdin.close()
        except OSError:
            try:
                if process.stdin is not None and not process.stdin.closed:
                    process.stdin.close()
            except OSError:
                pass
            try:
                process.terminate()
            except OSError:
                pass
            payload[:] = b"\0" * len(payload)
            return
        payload[:] = b"\0" * len(payload)

        self._password_process = process
        self._set_busy(True)
        self.status_label.set_visible(False)
        GLib.timeout_add(100, self._poll_password_process)

    @staticmethod
    def _password_helper_is_compatible() -> bool:
        try:
            return _PASSWORD_HELPER.is_file() and os.access(_PASSWORD_HELPER, os.X_OK)
        except OSError:
            return False

    @staticmethod
    def _current_user_name() -> str | None:
        try:
            user_name = pwd.getpwuid(os.getuid()).pw_name
        except (KeyError, OSError):
            return None

        valid_initial = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_"
        valid_remaining = valid_initial + ".-"
        if (
            not user_name
            or len(user_name) > 32
            or user_name[0] not in valid_initial
            or any(character not in valid_remaining for character in user_name[1:])
        ):
            return None
        return user_name

    def _poll_password_process(self) -> bool:
        process = self._password_process
        if process is None:
            return GLib.SOURCE_REMOVE

        return_code = process.poll()
        if return_code is None:
            return GLib.SOURCE_CONTINUE

        self._password_process = None
        self._set_busy(False)
        self.entry_password.set_text("")
        self.entry_confirm.set_text("")
        self.status_label.set_visible(False)
        return GLib.SOURCE_REMOVE

    def _set_busy(self, busy: bool) -> None:
        self.entry_password.set_sensitive(not busy)
        self.entry_confirm.set_sensitive(not busy)
        self.chk_terms.set_sensitive(not busy)
        self.btn_save.set_sensitive(not busy and self._passwords_match())

    def _passwords_match(self) -> bool:
        password = self.entry_password.get_text()
        return (
            self._password_is_valid(password)
            and password == self.entry_confirm.get_text()
        )

    @staticmethod
    def _password_is_valid(password: str) -> bool:
        encoded = password.encode("utf-8")
        return (
            bool(encoded)
            and len(encoded) <= _LEGACY_MAX_PASSWORD_BYTES
            and all(0x20 <= character <= 0x7E for character in encoded)
            and "'" not in password
            and "\\" not in password
        )

    def _show_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.set_label(message)
        style_context = self.status_label.get_style_context()
        style_context.remove_class("success")
        style_context.remove_class("error")
        if error:
            style_context.add_class("error")
        self.status_label.set_visible(True)

def build() -> Gtk.Widget:
    # legacy helper kept for backward compatibility
    return AdminPasswordPage()
