from __future__ import annotations

from pathlib import Path
import subprocess
from typing import Any

from i18n import _

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Gio, GLib


_UI_FILE = str(Path(__file__).with_name("system_customization.ui"))


@Gtk.Template(filename=_UI_FILE)
class SystemCustomizationPage(Gtk.Box):
    __gtype_name__ = "SystemCustomizationPage"

    img_light: Gtk.Picture = Gtk.Template.Child()
    label_light: Gtk.Label = Gtk.Template.Child()
    img_dark: Gtk.Picture = Gtk.Template.Child()
    label_dark: Gtk.Label = Gtk.Template.Child()
    left_panel: Gtk.Box = Gtk.Template.Child()
    right_panel: Gtk.Box = Gtk.Template.Child()

    left_title: Gtk.Label = Gtk.Template.Child()
    left_desc: Gtk.Label = Gtk.Template.Child()
    btn_background: Gtk.Button = Gtk.Template.Child()

    right_title: Gtk.Label = Gtk.Template.Child()
    right_desc: Gtk.Label = Gtk.Template.Child()
    btn_display: Gtk.Button = Gtk.Template.Child()
    theme_status_label: Gtk.Label = Gtk.Template.Child()

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.init_template()

        self._theme_settings = None
        self._selected_mode = "light"
        self._initialize_theme_settings()

        # try to set images from project images folder
        try:
            proj_images = Path(__file__).resolve().parents[2] / "images"
            light_png = proj_images / "light-mode.png"
            dark_png = proj_images / "dark-mode.png"

            if light_png.exists():
                gfile = Gio.File.new_for_path(str(light_png))
                self.img_light.set_file(gfile)
                self.img_light.set_filename(str(light_png))

            if dark_png.exists():
                gfile2 = Gio.File.new_for_path(str(dark_png))
                self.img_dark.set_file(gfile2)
                self.img_dark.set_filename(str(dark_png))
        except Exception:
            # ignore image load errors
            pass

        # connect buttons to simple handlers (pages using this can override signals)
        try:
            self.btn_background.connect("clicked", self._on_btn_background_clicked)
            self.btn_display.connect("clicked", self._on_btn_display_clicked)
        except Exception:
            pass

        # make panels clickable: add gesture controllers
        try:
            left_gst = Gtk.GestureClick.new()
            left_gst.connect("released", lambda *_: self._select_mode("light"))
            self.left_panel.add_controller(left_gst)

            right_gst = Gtk.GestureClick.new()
            right_gst.connect("released", lambda *_: self._select_mode("dark"))
            self.right_panel.add_controller(right_gst)
        except Exception:
            # if gestures unavailable, ignore
            pass

        # apply initial selection
        self._apply_selection()

    def _on_btn_background_clicked(self, *_args) -> None:
        self._open_control_center_panel(
            "background", _("Não foi possível abrir as configurações de aparência.")
        )

    def _on_btn_display_clicked(self, *_args) -> None:
        self._open_control_center_panel(
            "display", _("Não foi possível abrir as configurações de tela.")
        )

    def _open_control_center_panel(self, panel: str, heading: str) -> None:
        try:
            subprocess.Popen(
                ["gnome-control-center", panel], start_new_session=True
            )
        except OSError as error:
            root = self.get_root()
            parent = root if isinstance(root, Gtk.Window) else None
            dialog = Adw.MessageDialog.new(parent, heading, str(error))
            dialog.add_response("close", _("Fechar"))
            dialog.set_default_response("close")
            dialog.set_close_response("close")
            dialog.present()

    def _select_mode(self, mode: str) -> None:
        if mode not in ("light", "dark") or self._theme_settings is None:
            return

        color_scheme = "prefer-dark" if mode == "dark" else "default"
        if not self._theme_settings.is_writable("color-scheme"):
            self._update_theme_setting_status()
            return

        try:
            if not self._theme_settings.set_string("color-scheme", color_scheme):
                self._show_theme_setting_error(
                    _("Não foi possível salvar a preferência de tema do sistema.")
                )
                self._selected_mode = self._mode_from_system_setting(
                    self._theme_settings.get_string("color-scheme")
                )
                self._apply_selection()
                return
        except GLib.Error:
            self._show_theme_setting_error(
                _("Não foi possível salvar a preferência de tema do sistema.")
            )
            self._selected_mode = self._mode_from_system_setting(
                self._theme_settings.get_string("color-scheme")
            )
            self._apply_selection()
            return

        self._selected_mode = mode
        self._update_theme_setting_status()
        self._apply_selection()

    def _initialize_theme_settings(self) -> None:
        try:
            schema_source = Gio.SettingsSchemaSource.get_default()
            schema = (
                schema_source.lookup("org.gnome.desktop.interface", True)
                if schema_source is not None
                else None
            )
            if schema is None or not schema.has_key("color-scheme"):
                raise RuntimeError("GNOME color-scheme setting is unavailable")

            self._theme_settings = Gio.Settings.new("org.gnome.desktop.interface")
            self._selected_mode = self._mode_from_system_setting(
                self._theme_settings.get_string("color-scheme")
            )
            self._theme_settings.connect(
                "changed::color-scheme", self._on_system_color_scheme_changed
            )
            self._theme_settings.connect(
                "writable-changed::color-scheme", self._on_theme_setting_writable_changed
            )
        except (GLib.Error, RuntimeError):
            self._theme_settings = None

        self._update_theme_setting_status()
        self._apply_selection()

    @staticmethod
    def _mode_from_system_setting(color_scheme: str) -> str:
        return "dark" if color_scheme == "prefer-dark" else "light"

    def _on_system_color_scheme_changed(self, settings, _key: str) -> None:
        self._selected_mode = self._mode_from_system_setting(
            settings.get_string("color-scheme")
        )
        self._apply_selection()

    def _on_theme_setting_writable_changed(self, *_args) -> None:
        self._update_theme_setting_status()

    def _update_theme_setting_status(self) -> None:
        available = self._theme_settings is not None
        writable = available and self._theme_settings.is_writable("color-scheme")
        self.left_panel.set_sensitive(writable)
        self.right_panel.set_sensitive(writable)

        if not available:
            self._show_theme_setting_error(
                _("A preferência de tema do sistema não está disponível nesta sessão.")
            )
        elif not writable:
            self._show_theme_setting_error(
                _("A alteração do tema do sistema está bloqueada para este usuário.")
            )
        else:
            self.theme_status_label.set_visible(False)

    def _show_theme_setting_error(self, message: str) -> None:
        self.theme_status_label.set_label(message)
        self.theme_status_label.set_visible(True)

    def _apply_selection(self) -> None:
        # ensure only the selected panel has the 'selected' style class
        try:
            lp_ctx = self.left_panel.get_style_context()
            rp_ctx = self.right_panel.get_style_context()
            if self._selected_mode == "light":
                lp_ctx.add_class("selected")
                rp_ctx.remove_class("selected")
            else:
                rp_ctx.add_class("selected")
                lp_ctx.remove_class("selected")
        except Exception:
            pass


def build() -> Gtk.Widget:
    return SystemCustomizationPage()
