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
import shlex
import subprocess
import sys
import threading
from pathlib import Path

from oem import (
    DEFAULT_OEM_PROFILE,
    OEM_PROFILES,
    company_name_for_profile,
    normalize_oem_profile,
)


_LANGUAGE_LOCALES = {
    "en": "en_US",
    "pt": "pt_BR",
}


def _is_c_locale(locale_name: str) -> bool:
    language = locale_name.split(".", 1)[0].split("@", 1)[0]
    return language.upper() in {"C", "POSIX"}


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


def _read_app_version(changelog_path: Path | None = None) -> str:
    paths = (changelog_path,) if changelog_path is not None else (
        Path(__file__).resolve().parent.parent / "debian" / "changelog",
        Path("/usr/share/doc/policorp-linux-welcome/changelog.Debian.gz"),
    )
    for path in paths:
        try:
            if path.suffix == ".gz":
                with gzip.open(path, "rt", encoding="utf-8") as changelog:
                    header = changelog.readline()
            else:
                with path.open(encoding="utf-8") as changelog:
                    header = changelog.readline()
        except (OSError, UnicodeError):
            continue

        match = re.match(r"^\S+\s+\(([^()\s]+)\)(?:\s|$)", header)
        if match:
            return match.group(1)
    return _NOT_AVAILABLE


def _read_system_name(os_release_path: Path | None = None) -> str:
    path = os_release_path or Path("/etc/os-release")
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return "Policorp Linux"

    for line in lines:
        key, separator, value = line.partition("=")
        if key != "PRETTY_NAME" or not separator:
            continue
        try:
            parsed = shlex.split(value, posix=True)
        except ValueError:
            return "Policorp Linux"
        return parsed[0] if len(parsed) == 1 and parsed[0] else "Policorp Linux"
    return "Policorp Linux"


def _has_installed_oem_package() -> bool:
    try:
        result = subprocess.run(
            [
                "dpkg-query",
                "-W",
                "-f=${db:Status-Abbrev} ${binary:Package}\\n",
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return False

    if result.returncode != 0:
        return False

    for line in result.stdout.splitlines():
        fields = line.split(maxsplit=1)
        if (
            len(fields) == 2
            and fields[0].startswith("ii")
            and "oem" in fields[1]
        ):
            return True
    return False


APP_NAME = "Policorp Linux Welcome"
APP_VERSION = _read_app_version()
SYSTEM_NAME = _read_system_name()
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
        self._about_company_name = company_name_for_profile(self._oem_profile)
        self._oem_check_complete = False
        self._has_oem_package = False
        self._close_requested = False
        self._allow_main_window_close = False
        self._main_window: Adw.ApplicationWindow | None = None
        self._view_stack: Adw.ViewStack | None = None
        self._main_menu = None
        self._exit_warning_dialog: Adw.AlertDialog | None = None

        try:
            ui.apply_material_icons_font()
        except Exception as e:
            # do not break startup on font load failure
            print(f"error applying material icons font at startup: {e}", file=sys.stderr)

        threading.Thread(target=self._check_oem_packages, daemon=True).start()

    def _check_oem_packages(self) -> None:
        has_oem_package = _has_installed_oem_package()
        GLib.idle_add(self._apply_oem_check_result, has_oem_package)

    def _apply_oem_check_result(self, has_oem_package: bool) -> bool:
        self._oem_check_complete = True
        self._has_oem_package = has_oem_package

        if self._main_menu is not None:
            self._main_menu.set_password_warning_visible(has_oem_package)

        if self._close_requested:
            self._close_requested = False
            if has_oem_package:
                self._show_exit_warning()
            elif self._main_window is not None:
                self._allow_main_window_close = True
                self._main_window.close()

        return GLib.SOURCE_REMOVE

    def do_activate(self) -> None:
        _set_message_locale(os.environ.get("LANGUAGE"))

        existing = self.props.active_window
        if existing is not None:
            existing.present()
            return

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

        view_stack.connect("notify::visible-child-name", lambda *_: update_back_visibility())

        # load pages (.ui + .py) and add to view stack
        try:
            from pages.main_menu.main_menu import MainMenuPage
        except Exception as e:
            print(f"error importing pages: {e}", file=sys.stderr)
            self.quit()
            return

        main_menu = MainMenuPage(oem_profile=self._oem_profile)
        self._main_menu = main_menu
        main_menu.set_password_warning_visible(
            self._oem_check_complete and self._has_oem_package
        )
        main_menu.register_pages(view_stack)

        def on_open_page(_page: object, target_page: str, card_title: str) -> None:
            self.selected_header_title = card_title
            view_stack.props.visible_child_name = target_page

        main_menu.connect("open-page", on_open_page)

        # initial back button state
        update_back_visibility()

        window.present()

    def _on_main_window_close_request(
        self, _window: Adw.ApplicationWindow
    ) -> bool:
        if self._allow_main_window_close:
            self._allow_main_window_close = False
            return False

        if not self._oem_check_complete:
            self._close_requested = True
            return True

        if not self._has_oem_package:
            return False

        self._show_exit_warning()
        return True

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
            self._allow_main_window_close = True
            self._main_window.close()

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
            developer_name=self._about_company_name or _("Carregando…"),
            comments=SYSTEM_NAME,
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
