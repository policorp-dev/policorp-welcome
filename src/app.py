#!/usr/bin/env python3
"""
simple gtk4 + libadwaita app using a .ui for the main window

runtime requirements (see Dockerfile):
- python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1 (>= 1.7)

run:
  python3 src/app.py
"""

from __future__ import annotations

import argparse
import gzip
import locale
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

from oem import (
    DEFAULT_OEM_PROFILE,
    OEM_PROFILES,
    PASSWORD_STATUS_MARKER,
    normalize_oem_profile,
    recovery_conditions_met,
)


_LANGUAGE_LOCALES = {
    "en": "en_US",
    "pt": "pt_BR",
}


def _is_c_locale(locale_name: str) -> bool:
    language = locale_name.split(".", 1)[0].split("@", 1)[0]
    return language.upper() in {"C", "POSIX"}


def _preserve_portuguese_fallback(language: str) -> str:
    preferences = language.split(":")
    for index, preference in enumerate(preferences):
        normalized = preference.strip().split("@", 1)[0].split(".", 1)[0]
        normalized = normalized.replace("-", "_").lower()
        if normalized == "pt" or normalized.startswith("pt_"):
            if index + 1 < len(preferences) and _is_c_locale(preferences[index + 1]):
                return language
            return ":".join(
                (*preferences[: index + 1], "C", *preferences[index + 1 :])
            )
    return language


def _set_message_locale(language: str | None) -> None:
    if not language:
        return

    try:
        current_locale = locale.setlocale(locale.LC_MESSAGES)
    except locale.Error:
        current_locale = "C"

    if not _is_c_locale(current_locale):
        return

    first_language = language.split(":", 1)[0]
    base, separator, modifier = first_language.partition("@")
    candidates = [first_language]
    if "." not in base:
        candidates.extend((
            f"{base}.UTF-8{separator}{modifier}",
            f"{base}.utf8{separator}{modifier}",
        ))

    fallback_locale = _LANGUAGE_LOCALES.get(base.split("_", 1)[0].lower())
    if fallback_locale and "_" not in base:
        candidates.extend((
            f"{fallback_locale}.UTF-8{separator}{modifier}",
            f"{fallback_locale}.utf8{separator}{modifier}",
            f"{fallback_locale}{separator}{modifier}",
        ))

    for candidate in candidates:
        try:
            locale.setlocale(locale.LC_MESSAGES, candidate)
            break
        except locale.Error:
            continue


def _configure_arguments(argv: list[str]) -> tuple[list[str], str]:
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--language", metavar="LOCALE")
    parser.add_argument(
        "--oem",
        metavar="PROFILE",
        type=normalize_oem_profile,
        choices=OEM_PROFILES,
        default=DEFAULT_OEM_PROFILE,
    )
    options, remaining_args = parser.parse_known_args(argv[1:])

    language = (
        options.language
        if options.language is not None
        else os.environ.get("LANGUAGE")
    )
    if language is not None:
        language = language.strip()
        if not language:
            if options.language is not None:
                parser.error("--language requires a non-empty locale")
        else:
            language = _preserve_portuguese_fallback(language)
            os.environ["LANGUAGE"] = language
            _set_message_locale(language)

    return [argv[0], *remaining_args], options.oem


sys.argv[:], APP_OEM_PROFILE = _configure_arguments(sys.argv)

from i18n import APP_DOMAIN, _

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Gio, GLib
import ui_utils as ui


_NOT_AVAILABLE = _("Não disponível")


def _read_changelog_version(path: Path) -> str | None:
    try:
        if path.suffix == ".gz":
            with gzip.open(path, "rt", encoding="utf-8") as changelog:
                header = changelog.readline()
        else:
            with path.open(encoding="utf-8") as changelog:
                header = changelog.readline()
    except (OSError, UnicodeError):
        return None

    match = re.match(r"^\S+\s+\(([^()\s]+)\)(?:\s|$)", header)
    return match.group(1) if match else None


def _read_installed_package_version() -> str | None:
    try:
        result = subprocess.run(
            [
                "dpkg-query",
                "-W",
                "-f=${db:Status-Status}\\n${Version}",
                "policorp-linux-welcome",
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    package_status, separator, version = result.stdout.partition("\n")
    version = version.strip()
    if (
        result.returncode != 0
        or not separator
        or package_status != "installed"
        or not re.fullmatch(r"[0-9][A-Za-z0-9.+:~-]*", version)
    ):
        return None
    return version


def _read_app_version(changelog_path: Path | None = None) -> str:
    if changelog_path is not None:
        return _read_changelog_version(changelog_path) or _NOT_AVAILABLE

    checkout_changelog = (
        Path(__file__).resolve().parent.parent / "debian" / "changelog"
    )
    version = _read_changelog_version(checkout_changelog)
    if version:
        return version

    version = _read_installed_package_version()
    if version:
        return version

    for path in (
        Path("/usr/share/doc/policorp-linux-welcome/changelog.gz"),
        Path("/usr/share/doc/policorp-linux-welcome/changelog.Debian.gz"),
    ):
        version = _read_changelog_version(path)
        if version:
            return version

    return _NOT_AVAILABLE


APP_NAME = "Policorp Linux Welcome"
APP_VERSION = _read_app_version()
APP_DEVELOPER_NAME = "Policorp Tecnologia Ltda"
APP_ICON = "home"


class SimpleAdwApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id="com.example.SimpleAdwApp",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )

        Adw.init()
        self.selected_header_title = ""
        self.about_window: Adw.AboutWindow | None = None
        self._oem_profile = APP_OEM_PROFILE
        self._allow_main_window_close = False
        self._close_finalization_started = False
        self._recovery_check_started = False
        self._recovery_check_complete = False
        self._recovery_conditions_met = False
        self._close_requested_during_recovery_check = False
        self._main_window: Adw.ApplicationWindow | None = None
        self._view_stack: Adw.ViewStack | None = None
        self._main_menu = None
        self._exit_warning_dialog: Adw.AlertDialog | None = None

        try:
            ui.apply_material_icons_font()
        except Exception as e:
            # do not break startup on font load failure
            print(f"error applying material icons font at startup: {e}", file=sys.stderr)

    def do_activate(self) -> None:
        _set_message_locale(os.environ.get("LANGUAGE"))

        existing = self.props.active_window
        if existing is not None:
            existing.present()
            return

        self._close_finalization_started = False

        try:
            ui.apply_global_css()
        except Exception as e:
            print(f"error applying global css: {e}", file=sys.stderr)

        # locate the main window ui next to this file
        ui_path = Path(__file__).with_name("main_window.ui")
        builder = Gtk.Builder()
        builder.set_translation_domain(APP_DOMAIN)
        try:
            builder.add_from_file(str(ui_path))
        except GLib.Error as e:
            print(f"error loading ui '{ui_path}': {e}", file=sys.stderr)
            self.quit()
            return

        window = builder.get_object("main_window")

        window.set_application(self)
        self._main_window = window
        window.connect("close-request", self._on_main_window_close_request)

        view_stack = builder.get_object("view_stack")
        self._view_stack = view_stack
        back_button = builder.get_object("back_button")
        about_button = builder.get_object("about_button")
        header_title_label = builder.get_object("header_title_label")
        about_button.update_property([Gtk.AccessibleProperty.LABEL], [_('Sobre')])

        # small helper to update back button visibility
        def update_back_visibility() -> None:
            name = view_stack.props.visible_child_name

            back_button.set_visible(bool(name) and name != "main_menu")
            show_title = bool(name) and name != "main_menu"
            header_title_label.set_visible(show_title)
            header_title_label.set_label(self.selected_header_title or "")

        def on_back_clicked(_btn: Gtk.Button) -> None:
            view_stack.set_visible_child_name("main_menu")
            view_stack.props.visible_child_name = "main_menu"

        back_button.connect("clicked", on_back_clicked)
        about_button.connect("clicked", lambda _button: self._show_about(window))

        def on_visible_child_changed(*_args: object) -> None:
            update_back_visibility()
            if view_stack.props.visible_child_name == "main_menu":
                self._update_password_warning()

        view_stack.connect("notify::visible-child-name", on_visible_child_changed)

        # load pages (.ui + .py) and add to view stack
        try:
            from pages.main_menu.main_menu import MainMenuPage
        except Exception as e:
            print(f"error importing pages: {e}", file=sys.stderr)
            self.quit()
            return

        main_menu = MainMenuPage(oem_profile=self._oem_profile)
        self._main_menu = main_menu
        main_menu.register_pages(view_stack)
        if self._recovery_check_complete:
            main_menu.set_recovery_available(self._recovery_conditions_met)
            self._update_password_warning()

        def on_open_page(_page: object, target_page: str, card_title: str) -> None:
            self.selected_header_title = card_title
            view_stack.props.visible_child_name = target_page

        main_menu.connect("open-page", on_open_page)

        # initial back button state
        update_back_visibility()

        window.present()
        self._start_recovery_check()

    def _start_recovery_check(self) -> None:
        if self._recovery_check_started:
            return
        self._recovery_check_started = True

        def check_recovery_conditions() -> None:
            try:
                available = recovery_conditions_met()
            except Exception:
                available = False
            GLib.idle_add(self._on_recovery_check_complete, available)

        threading.Thread(target=check_recovery_conditions, daemon=True).start()

    def _on_recovery_check_complete(self, available: bool) -> bool:
        self._recovery_conditions_met = available
        self._recovery_check_complete = True
        if self._main_menu is not None:
            self._main_menu.set_recovery_available(available)
        self._update_password_warning()

        if self._close_requested_during_recovery_check:
            self._close_requested_during_recovery_check = False
            if self._should_show_password_warning():
                self._show_exit_warning()
            else:
                self._finalize_close()
        return GLib.SOURCE_REMOVE

    def _should_show_password_warning(self) -> bool:
        return (
            self._recovery_check_complete
            and self._recovery_conditions_met
            and not PASSWORD_STATUS_MARKER.is_file()
        )

    def _update_password_warning(self) -> None:
        if self._main_menu is not None:
            self._main_menu.set_password_warning_visible(
                self._should_show_password_warning()
            )

    def _on_main_window_close_request(
        self, _window: Adw.ApplicationWindow
    ) -> bool:
        if self._allow_main_window_close:
            self._allow_main_window_close = False
            return False

        if not self._recovery_check_complete:
            self._close_requested_during_recovery_check = True
            return True

        return self._continue_close_request()

    def _continue_close_request(self) -> bool:
        if self._should_show_password_warning():
            self._show_exit_warning()
        else:
            self._finalize_close()

        return True

    def _finalize_close(self) -> None:
        if self._close_finalization_started:
            return
        self._close_finalization_started = True

        def notify_data_sender_and_close() -> None:
            try:
                result = subprocess.run(
                    ["dpkg", "-l"],
                    capture_output=True,
                    timeout=5,
                )
            except (OSError, subprocess.SubprocessError) as error:
                print(f"error checking oem-data-sender: {error}", file=sys.stderr)
            else:
                if b"oem-data-sender" in result.stdout:
                    try:
                        Path("/opt/.sender").write_text("0\n", encoding="utf-8")
                    except OSError as error:
                        print(f"error updating /opt/.sender: {error}", file=sys.stderr)

            GLib.idle_add(self._complete_close_finalization)

        threading.Thread(target=notify_data_sender_and_close, daemon=True).start()

    def _complete_close_finalization(self) -> bool:
        if self._main_window is not None:
            self._allow_main_window_close = True
            self._main_window.close()
        return GLib.SOURCE_REMOVE

    def _show_exit_warning(self) -> None:
        if self._main_window is None:
            return
        if self._exit_warning_dialog is not None:
            self._exit_warning_dialog.present(self._main_window)
            return

        dialog = Adw.AlertDialog.new(
            _("Lembrete de segurança"),
            _("Considere alterar a senha do administrador antes de fechar o aplicativo."),
        )
        dialog.add_response("cancel", _("Cancelar"))
        dialog.add_response("close-anyway", _("Fechar mesmo assim"))
        dialog.add_response("change-password", _("Alterar senha"))
        dialog.set_response_appearance(
            "change-password", Adw.ResponseAppearance.SUGGESTED
        )
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        dialog.connect("response", self._on_exit_warning_response)
        self._exit_warning_dialog = dialog
        dialog.present(self._main_window)

    def _on_exit_warning_response(
        self, dialog: Adw.AlertDialog, response: str
    ) -> None:
        if self._exit_warning_dialog is dialog:
            self._exit_warning_dialog = None

        if response == "change-password":
            if self._main_menu is not None and self._view_stack is not None:
                self.selected_header_title = self._main_menu.password_title.get_label()
                self._view_stack.set_visible_child_name("admin_password")
            return

        if response == "close-anyway" and self._main_window is not None:
            self._finalize_close()

    def _show_about(self, main_window: Adw.ApplicationWindow) -> None:
        if self.about_window is not None and self.about_window.get_visible():
            self.about_window.present()
            return

        about_window = Adw.AboutWindow(
            application=self,
            transient_for=main_window,
            modal=True,
            title=_("Sobre"),
            application_name=APP_NAME,
            version=APP_VERSION,
            developer_name=APP_DEVELOPER_NAME,
            application_icon=APP_ICON,
        )
        about_window.connect("close-request", self._on_about_closed)
        self.about_window = about_window
        about_window.present()

    def _on_about_closed(self, about_window: Adw.AboutWindow) -> bool:
        if self.about_window is about_window:
            self.about_window = None
        return False

def main(argv: list[str] | None = None) -> int:
    app = SimpleAdwApp()
    return int(app.run(argv or sys.argv))


if __name__ == "__main__":
    raise SystemExit(main())
