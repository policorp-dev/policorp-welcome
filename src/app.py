#!/usr/bin/env python3
"""
simple gtk4 + libadwaita app using a .ui for the main window

runtime requirements (see Dockerfile):
- python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1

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
from typing import Callable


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


def _configure_language(argv: list[str]) -> list[str]:
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--language", metavar="LOCALE")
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

    return [argv[0], *remaining_args]


sys.argv[:] = _configure_language(sys.argv)

from i18n import APP_DOMAIN, _

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Gio, GLib
import ui_utils as ui


_NOT_AVAILABLE = _("Não disponível")
_DEFAULT_COMPANY_NAME = "Policorp Tecnologia Ltda"
_COMPANY_NAMES = {
    "vaio": "VAIO",
    "positivo": "Positivo Tecnologia SA",
}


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


def _company_name_for_profile(profile: str | None) -> str:
    return _COMPANY_NAMES.get(profile or "", _DEFAULT_COMPANY_NAME)


def _company_name_from_profile(profile_lookup: Callable[[], str | None]) -> str:
    try:
        profile = profile_lookup()
    except Exception:
        profile = None
    return _company_name_for_profile(profile)


def _legacy_oem_profile() -> str:
    for profile, command in (
        ("vaio", "dpkg -l | grep -q oem-vaio"),
        ("positivo", "dpkg -l | grep -q oem-positivo"),
    ):
        try:
            if subprocess.run(command, shell=True).returncode == 0:
                return profile
        except Exception:
            pass
    return "policorp"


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
        self._about_company_name: str | None = None
        self._oem_profile: str | None = None
        self._main_menu_profile_updater: Callable[[str], None] | None = None
        self._about_company_lookup_started = False

        try:
            ui.apply_material_icons_font()
        except Exception as e:
            # do not break startup on font load failure
            print(f"error applying material icons font at startup: {e}", file=sys.stderr)

        self._start_about_company_lookup()

    def _start_about_company_lookup(self) -> None:
        if self._about_company_lookup_started:
            return
        self._about_company_lookup_started = True
        threading.Thread(target=self._load_about_company, daemon=True).start()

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

        view_stack = builder.get_object("view_stack")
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

        main_menu = MainMenuPage()
        self._main_menu_profile_updater = main_menu.set_oem_profile
        if self._oem_profile is not None:
            self._main_menu_profile_updater(self._oem_profile)
        main_menu.register_pages(view_stack)

        def on_open_page(_page: object, target_page: str, card_title: str) -> None:
            self.selected_header_title = card_title
            view_stack.props.visible_child_name = target_page

        main_menu.connect("open-page", on_open_page)

        # initial back button state
        update_back_visibility()

        window.present()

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

    def _load_about_company(self) -> None:
        profile = _legacy_oem_profile()
        company_name = _company_name_for_profile(profile)
        GLib.idle_add(self._apply_about_company, company_name, profile)

    def _apply_about_company(
        self, company_name: str, profile: str | None = None
    ) -> bool:
        self._about_company_name = company_name
        if profile is not None:
            self._oem_profile = profile
            if self._main_menu_profile_updater is not None:
                self._main_menu_profile_updater(profile)
        about_window = self.about_window
        if about_window is not None and about_window.get_visible():
            about_window.set_property("developer-name", company_name)
        return GLib.SOURCE_REMOVE


def main(argv: list[str] | None = None) -> int:
    app = SimpleAdwApp()
    return int(app.run(argv or sys.argv))


if __name__ == "__main__":
    raise SystemExit(main())
