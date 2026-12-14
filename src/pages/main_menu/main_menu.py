from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Dict, Any

from i18n import _

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gdk, Gio, Adw, GObject
from pages.admin_password.admin_password import AdminPasswordPage
from pages.system_customization.system_customization import SystemCustomizationPage
from pages.system_introduction.system_introduction import SystemIntroductionPage
from pages.system_recovery.system_recovery import SystemRecoveryPage
from pages.system_specifications.system_specifications import SystemSpecificationsPage
from pages.users_management.users_management import UsersManagementPage
from oem import DEFAULT_OEM_PROFILE

_UI_FILE = str(Path(__file__).with_name("main_menu.ui"))
_PASSWORD_HELPER = Path("/usr/share/policorp-linux-welcome/scripts/update-config")
_LINKS_BY_PROFILE = {
    "vaio": (
        "https://www.br.vaio.com/",
        "https://www.linkedin.com/company/vaio-corporation/",
        "https://www.youtube.com/@VaioBrasil",
    ),
    "positivo": (
        "https://loja.meupositivo.com.br/",
        "https://www.linkedin.com/company/positivo-tecnologia/posts/?feedView=all",
        "https://www.youtube.com/@maispositivotecnologia",
    ),
    "policorp": (
        "https://www.policorp.com.br/faq",
        "https://br.linkedin.com/company/policorp-tecnologia",
        "https://www.youtube.com/@policorptecnologia",
    ),
}

@Gtk.Template(filename=_UI_FILE)
class MainMenuPage(Gtk.Box):
    __gtype_name__ = "MainMenuPage"
    __gsignals__ = {
        "open-page": (GObject.SignalFlags.RUN_FIRST, None, (str, str)),
    }

    img_overlay: Gtk.Picture = Gtk.Template.Child()
    access_link: Gtk.LinkButton = Gtk.Template.Child()
    linkedin_link: Gtk.LinkButton = Gtk.Template.Child()
    youtube_link: Gtk.LinkButton = Gtk.Template.Child()
    linkedin_avatar: Adw.Avatar = Gtk.Template.Child()
    youtube_avatar: Adw.Avatar = Gtk.Template.Child()
    password_title: Gtk.Label = Gtk.Template.Child()
    password_warning: Adw.Banner = Gtk.Template.Child()
    gst_password_window: Gtk.GestureClick = Gtk.Template.Child()
    gst_system_customization: Gtk.GestureClick = Gtk.Template.Child()
    gst_users_management: Gtk.GestureClick = Gtk.Template.Child()
    gst_system_introduction: Gtk.GestureClick = Gtk.Template.Child()
    gst_system_specifications: Gtk.GestureClick = Gtk.Template.Child()
    conditional_option_button: Gtk.Button = Gtk.Template.Child()
    conditional_option_icon: Gtk.Label = Gtk.Template.Child()
    conditional_option_title: Gtk.Label = Gtk.Template.Child()
    video_link: Gtk.Button = Gtk.Template.Child()
    system_customization_title: Gtk.Label = Gtk.Template.Child()
    users_management_title: Gtk.Label = Gtk.Template.Child()
    system_introduction_title: Gtk.Label = Gtk.Template.Child()
    system_specifications_title: Gtk.Label = Gtk.Template.Child()

    def __init__(
        self, oem_profile: str = DEFAULT_OEM_PROFILE, **kwargs: Any
    ) -> None:
        super().__init__(**kwargs)
        self.init_template()
        self.access_link.set_label(_("Carregando…"))
        self.access_link.set_sensitive(False)
        self.linkedin_link.set_sensitive(False)
        self.youtube_link.set_sensitive(False)
        self.access_link.update_property(
            [Gtk.AccessibleProperty.LABEL], [_('Acesse:')]
        )
        self.linkedin_link.update_property(
            [Gtk.AccessibleProperty.LABEL], ["LinkedIn"]
        )
        self.youtube_link.update_property(
            [Gtk.AccessibleProperty.LABEL], ["YouTube"]
        )
        self.set_oem_profile(oem_profile)
        self._recovery_available: bool | None = None
        self.set_recovery_available(None)
        self.set_password_warning_visible(False)
        self.password_warning.connect(
            "button-clicked", self.on_password_window_released
        )
        self.gst_password_window.connect("released", self.on_password_window_released)
        self.conditional_option_button.connect(
            "clicked", self.on_conditional_option_clicked
        )
        try:
            self.gst_system_customization.connect("released", self.on_system_customization_released)
        except Exception:
            pass
        try:
            self.gst_users_management.connect("released", self.on_users_management_released)
        except Exception:
            pass
        try:
            self.gst_system_introduction.connect("released", self.on_system_introduction_released)
        except Exception:
            pass
        self.gst_system_specifications.connect("released", self.on_system_specifications_released)

        try:
            images_dir = Path(__file__).parents[2] / "images"

            bg_path = images_dir / "background-header.png"
            if bg_path.exists():
                self.img_overlay.set_filename(str(bg_path))

            def _set_avatar_image(widget: Adw.Avatar, filename: str) -> None:
                try:
                    path = images_dir / filename
                    if path.exists():
                        gfile = Gio.File.new_for_path(str(path))
                        texture = Gdk.Texture.new_from_file(gfile)
                        widget.set_custom_image(texture)
                except Exception:
                    # silent: just skip setting image
                    pass

            _set_avatar_image(self.linkedin_avatar, "linkedin.png")
            _set_avatar_image(self.youtube_avatar, "youtube.png")
        except Exception:
            # do not break page construction
            pass

        # example of conditional visibility if optional ids exist
        use_a = os.environ.get("USE_COND_A", "").strip() in ("1", "true", "True", "A")
        try:
            btn_cond_a = self.get_template_child(self.__class__, "btn_cond_a")
            btn_cond_b = self.get_template_child(self.__class__, "btn_cond_b")
            btn_cond_a.set_visible(use_a)
            btn_cond_b.set_visible(not use_a)
        except Exception:
            # ignore if ids do not exist in .ui
            pass

    def set_oem_profile(self, profile: str) -> None:
        self.oem_profile = profile
        access_url, linkedin_url, youtube_url = _LINKS_BY_PROFILE.get(
            profile, _LINKS_BY_PROFILE["policorp"]
        )
        self.access_link.set_uri(access_url)
        self.access_link.set_label(access_url)
        self.access_link.set_sensitive(True)
        self.access_link.update_property(
            [Gtk.AccessibleProperty.LABEL], [f"{_('Acesse:')} {access_url}"]
        )

        self.linkedin_link.set_uri(linkedin_url)
        self.linkedin_link.set_sensitive(True)
        self.youtube_link.set_uri(youtube_url)
        self.youtube_link.set_sensitive(True)

    def set_recovery_available(self, available: bool | None) -> None:
        self._recovery_available = available
        is_recovery_option = available is True
        option_title = _(
            "Sistema de Recuperação"
            if is_recovery_option
            else "Instalar Codecs Multimídia"
        )
        option_icon = "settings_backup_restore" if is_recovery_option else "perm_media"
        self.conditional_option_title.set_label(option_title)
        self.conditional_option_icon.set_label(option_icon)
        self.conditional_option_button.set_sensitive(available is not None)
        self.conditional_option_button.update_property(
            [Gtk.AccessibleProperty.LABEL], [option_title]
        )

    def set_password_warning_visible(self, visible: bool) -> None:
        self.password_warning.set_revealed(visible)

    def card_titles(self) -> Dict[str, str]:
        mapping = {
            "gst_password_window": self.password_title
            , "gst_system_customization": self.system_customization_title
            , "gst_users_management": self.users_management_title
            , "gst_system_introduction": self.system_introduction_title
            , "gst_system_specifications": self.system_specifications_title
            , "conditional_option_button": self.conditional_option_title
        }
        titles: Dict[str, str] = {}
        for key, label in mapping.items():
            titles[key] = (label.get_label() or "").strip()
        return titles

    def register_pages(self, view_stack: Adw.ViewStack) -> None:
        page = view_stack.add_titled(self, "main_menu", _("Principal"))
        page.set_icon_name("go-home-symbolic")

        admin_page = AdminPasswordPage()
        view_stack.add_titled(admin_page, "admin_password", _("Administrador"))

        sys_page = SystemCustomizationPage()
        view_stack.add_titled(sys_page, "system_customization", _("Customização do Sistema"))

        users_page = UsersManagementPage()
        view_stack.add_titled(users_page, "users_management", _("Controle de Usuários"))

        introduction_page = SystemIntroductionPage()
        self.video_link.connect("clicked", introduction_page.on_video_button_clicked)
        view_stack.add_titled(introduction_page, "system_introduction", _("Introdução ao Sistema"))

        recovery_page = SystemRecoveryPage()
        view_stack.add_titled(
            recovery_page, "system_recovery", _("Sistema de Recuperação")
        )

        specifications_page = SystemSpecificationsPage(oem_profile=self.oem_profile)
        view_stack.add_titled(specifications_page, "system_specifications", _("Informações do Sistema"))

    def on_password_window_released(self, *_args: object) -> None:
        title = (self.password_title.get_label() or "").strip()
        if not _PASSWORD_HELPER.is_file():
            try:
                subprocess.Popen(
                    ["gnome-control-center", "system", "users"],
                    start_new_session=True,
                )
            except OSError:
                pass
            return
        self.emit("open-page", "admin_password", title)

    def on_codec_installer_released(self, *_args: object) -> None:
        installer = Path("/usr/share/policorp-codecs/codec-multimedia")
        if not installer.is_file():
            self._show_codec_installer_error(
                _("O instalador de codecs multimídia não está disponível neste sistema.")
            )
            return

        try:
            subprocess.Popen([str(installer)], start_new_session=True)
        except OSError as error:
            self._show_codec_installer_error(
                _("Não foi possível iniciar o instalador de codecs multimídia: {error}").format(
                    error=error
                )
            )

    def on_conditional_option_clicked(self, *_args: object) -> None:
        if self._recovery_available is True:
            title = (self.conditional_option_title.get_label() or "").strip()
            self.emit("open-page", "system_recovery", title)
            return
        self.on_codec_installer_released()

    def _show_codec_installer_error(self, message: str) -> None:
        root = self.get_root()
        parent = root if isinstance(root, Gtk.Window) else None
        dialog = Adw.MessageDialog.new(
            parent, _("Instalar Codecs Multimídia"), message
        )
        dialog.add_response("close", _("Fechar"))
        dialog.set_default_response("close")
        dialog.set_close_response("close")
        dialog.present()

    def on_system_customization_released(self, *_args: object) -> None:
        title = (self.system_customization_title.get_label() or "").strip()
        self.emit("open-page", "system_customization", title)

    def on_users_management_released(self, *_args: object) -> None:
        title = (self.users_management_title.get_label() or "").strip()
        self.emit("open-page", "users_management", title)

    def on_system_introduction_released(self, *_args: object) -> None:
        title = (self.system_introduction_title.get_label() or "").strip()
        self.emit("open-page", "system_introduction", title)

    def on_system_specifications_released(self, *_args: object) -> None:
        title = (self.system_specifications_title.get_label() or "").strip()
        self.emit("open-page", "system_specifications", title)

